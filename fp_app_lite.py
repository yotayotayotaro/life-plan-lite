import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np

# ---------------------------------------------------------
# アプリ設定
# ---------------------------------------------------------
st.set_page_config(page_title="ライフプラン・シミュレーター (Pro)", layout="wide")

st.title('💰 人生設計シミュレーター (Pro / インフレ対応版)')
st.markdown("""
物価上昇（インフレ）や金利変動を詳細に設定し、将来の「実質的な資産価値」をシミュレーションします。
""")

# ---------------------------------------------------------
# サイドバー：詳細設定
# ---------------------------------------------------------
st.sidebar.header("⚙️ シナリオ設定")

# 1. 経済・市況 (Pro限定機能)
with st.sidebar.expander("📈 経済・インフレ設定", expanded=True):
    inflation_rate = st.sidebar.slider("物価上昇率 (年/%)", 0.0, 5.0, 2.0, 0.1, help="生活費や車の価格が毎年この率で上昇します") / 100
    income_growth = st.sidebar.slider("給与上昇率 (年/%)", -1.0, 5.0, 1.0, 0.1, help="現役時代の手取り収入の伸び率") / 100
    asset_yield = st.sidebar.slider("資産運用利回り (年/%)", 0.0, 10.0, 4.0, 0.1, help="投資信託などの期待リターン") / 100

# 2. 基本プロフィール
with st.sidebar.expander("👤 基本情報", expanded=True):
    current_age = st.number_input("現在の年齢", 20, 70, 35)
    retire_age = st.number_input("引退年齢", 50, 80, 65)
    life_expectancy = st.number_input("想定寿命", 70, 100, 95)
    current_asset = st.number_input("現在の貯蓄額 (万円)", 0, 50000, 500, step=50)

# 3. 収支 (現在価値で入力)
with st.sidebar.expander("💴 収入・支出 (現在の価値で入力)", expanded=False):
    st.caption("※将来分はインフレ率に応じて自動計算されます。")
    
    st.markdown("**現役時代**")
    monthly_income_work = st.number_input("月手取り給与 (万円)", 10, 300, 35)
    bonus_yearly = st.number_input("年間ボーナス手取り (万円)", 0, 2000, 100)
    monthly_expense_work = st.number_input("月基本生活費 (住居費除) (万円)", 5, 300, 18, help="家賃・ローン以外の生活費")
    yearly_expense_special = st.number_input("年間特別費 (旅行等) (万円)", 0, 500, 40)
    
    st.markdown("**老後**")
    monthly_pension = st.number_input("老後の月年金収入 (万円)", 0, 300, 16)
    monthly_expense_retire = st.number_input("老後の月基本生活費 (住居費除) (万円)", 5, 300, 15)

# 4. 住宅プラン
with st.sidebar.expander("🏠 住居費プラン", expanded=False):
    housing_type = st.radio("住まいの予定", ["住宅を購入する", "賃貸に住み続ける"])
    
    buy_house = False
    if housing_type == "住宅を購入する":
        buy_house = True
        house_price = st.number_input("物件価格 (万円)", 1000, 30000, 4500, step=100)
        down_payment = st.number_input("頭金 (万円)", 0, house_price, 500, step=50)
        loan_years = st.number_input("ローン期間 (年)", 1, 35, 35)
        interest_rate = st.number_input("住宅ローン金利 (%)", 0.1, 5.0, 1.5, step=0.1) / 100
        monthly_maintenance = st.number_input("購入後の月維持費 (万円)", 0, 20, 3, step=1, help="修繕積立金や固定資産税の月割り")
    else:
        current_rent = st.number_input("現在の家賃 (万円)", 0, 100, 12, step=1)

# 5. 車両プラン
with st.sidebar.expander("🚗 車両プラン", expanded=False):
    buy_car = st.checkbox("車を買い替える", value=True)
    if buy_car:
        car_price = st.number_input("現在の車の価格 (万円)", 50, 1500, 350, step=10)
        car_interval = st.number_input("買い替えサイクル (年)", 3, 20, 8)
        car_end_age = st.number_input("車を手放す年齢", 60, 90, 75)
    else:
        car_price = 0
        car_interval = 100
        car_end_age = 0

# ---------------------------------------------------------
# ロジック計算
# ---------------------------------------------------------
def calculate_loan_payment(principal, rate, years):
    if principal <= 0 or years <= 0: return 0
    if rate == 0:
        return principal / years * 10000 / 12
    else:
        r = rate / 12
        n = years * 12
        return principal * 10000 * r * (1 + r)**n / ((1 + r)**n - 1)

def run_simulation():
    ages = []
    assets_nominal = [] # 名目（額面）
    assets_real = []    # 実質（購買力）
    incomes = []
    expenses = []
    events = []
    
    current_money = current_asset * 10000
    current_annual_income = (monthly_income_work * 12 + bonus_yearly) * 10000
    
    # ローン計算 (固定金利仮定)
    loan_payment_monthly = 0
    loan_end_age = 0
    if buy_house:
        loan_end_age = current_age + loan_years
        loan_principal = house_price - down_payment
        if loan_principal > 0:
            loan_payment_monthly = calculate_loan_payment(loan_principal, interest_rate, loan_years)
            current_money -= down_payment * 10000

    for i, age in enumerate(range(current_age, life_expectancy + 1)):
        ages.append(age)
        event_msg = ""
        
        # インフレ係数 (現在の価値を1とした場合の、その年の物価倍率)
        inflation_factor = (1 + inflation_rate) ** i
        
        # --- 1. 収入 ---
        if age < retire_age:
            income = current_annual_income
            current_annual_income *= (1 + income_growth) # 給与上昇
        else:
            # 年金 (ここでは簡易的に固定として、インフレ負けするシナリオを描画)
            income = monthly_pension * 12 * 10000 
            if age == retire_age: event_msg += "🍵引退 "
        
        incomes.append(income / 10000)

        # --- 2. 支出 (基本生活費はインフレする) ---
        if age < retire_age:
            base_expense = (monthly_expense_work * 12 + yearly_expense_special) * 10000
        else:
            base_expense = (monthly_expense_retire * 12) * 10000
        
        base_expense *= inflation_factor
        
        # --- 3. 住居費 ---
        housing_cost = 0
        if buy_house:
            if age == current_age: event_msg += "🏠購入 "
            # ローン返済 (額面はインフレしない)
            if age < loan_end_age:
                housing_cost += loan_payment_monthly * 12
                if age == loan_end_age - 1: event_msg += "🎉完済 "
            
            # 管理費・修繕費 (インフレする)
            housing_cost += (monthly_maintenance * 12 * 10000) * inflation_factor
        else:
            # 家賃 (インフレする)
            housing_cost += (current_rent * 12 * 10000) * inflation_factor

        # --- 4. 車 (インフレする) ---
        car_cost = 0
        if buy_car and age <= car_end_age:
            if (age - current_age) > 0 and (age - current_age) % car_interval == 0:
                future_car_price = car_price * inflation_factor
                car_cost = future_car_price * 10000
                event_msg += "🚗買替 "
            if age == car_end_age: event_msg += "🚏返納 "

        total_expense = base_expense + housing_cost + car_cost
        expenses.append(total_expense / 10000)
        events.append(event_msg)

        # --- 資産増減 ---
        balance = income - total_expense
        investment_profit = current_money * asset_yield if current_money > 0 else 0
        current_money += (balance + investment_profit)
        
        assets_nominal.append(current_money / 10000)
        
        # 実質価値 (今の価値に引き直すといくらか)
        assets_real.append((current_money / 10000) / inflation_factor)

    return pd.DataFrame({
        "年齢": ages,
        "名目資産(額面)": assets_nominal,
        "実質資産(購買力)": assets_real,
        "収入": incomes,
        "支出": expenses,
        "イベント": events
    })

# ---------------------------------------------------------
# メイン画面表示
# ---------------------------------------------------------
try:
    df_result = run_simulation()
    min_asset = df_result['名目資産(額面)'].min()
    final_asset_nom = df_result.iloc[-1]['名目資産(額面)']
    final_asset_real = df_result.iloc[-1]['実質資産(購買力)']

    # 判定
    if min_asset < 0:
        status = "🚨 破産リスクあり"
        color = "red"
        advice = "インフレにより将来の支出が膨らみ、資金ショートします。運用利回りを上げるか、支出の削減が必要です。"
    elif final_asset_real < 0:
        status = "⚠️ 実質価値マイナス"
        color = "orange"
        advice = "額面上は黒字ですが、インフレ負けしています。購買力が落ちており、生活水準を維持できない可能性があります。"
    else:
        status = "✅ 安全圏"
        color = "green"
        advice = f"インフレ率 {inflation_rate*100}% でも、実質価値ベースで資産を維持できます。"

    # ダッシュボード
    col1, col2, col3 = st.columns(3)
    col1.metric("最終資産 (額面)", f"{int(final_asset_nom):,} 万円")
    col2.metric("最終資産 (実質価値)", f"{int(final_asset_real):,} 万円", 
                delta=f"{int(final_asset_real - final_asset_nom):,} 万円(目減り)", delta_color="inverse")
    col3.markdown(f"### 判定: :{color}[{status}]")
    st.info(advice)

    # タブ
    tab1, tab2, tab3 = st.tabs(["📊 シミュレーション", "🛡️ 保障額チェック", "📋 詳細データ"])

    with tab1:
        st.subheader("資産推移グラフ (名目 vs 実質)")
        st.caption("実線: 通帳の数字（名目） / 点線: 今の感覚での価値（実質）。点線が下がっていると『お金はあるけど貧しい』状態です。")
        
        fig = go.Figure()
        # 名目資産
        fig.add_trace(go.Scatter(
            x=df_result['年齢'], y=df_result['名目資産(額面)'],
            mode='lines', name='額面金額',
            line=dict(color=color, width=3),
            hovertemplate='%{y:,.0f}万円'
        ))
        # 実質資産
        fig.add_trace(go.Scatter(
            x=df_result['年齢'], y=df_result['実質資産(購買力)'],
            mode='lines', name='実質価値(購買力)',
            line=dict(color='gray', width=2, dash='dot'),
            hovertemplate='%{y:,.0f}万円(現在価値)'
        ))
        
        fig.add_hline(y=0, line_color="red", line_width=1)
        st.plotly_chart(fig, use_container_width=True)

    with tab2:
        st.subheader("🛡️ インフレ考慮後の必要保障額")
        st.markdown("万が一の際、残されたご家族がインフレ社会で生きていくために必要な金額を算出します。")
        
        current_housing_yearly = 0
        if not buy_house:
            rent_val = st.session_state.get('current_rent', 10) if 'current_rent' in locals() else 10
            current_housing_yearly = rent_val * 12
        else:
            current_housing_yearly = monthly_maintenance * 12
            
        base_annual_expense = (monthly_expense_work * 12 + yearly_expense_special) + current_housing_yearly

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### 前提条件")
            survivor_ratio = st.slider("遺族の生活費率 (%)", 50, 100, 70) / 100
            years_needed = st.number_input("保障期間 (年)", 1, 30, 20)
            
            # インフレ調整: 将来必要になる金額の合計
            total_needed_inflated = 0
            for y in range(years_needed):
                total_needed_inflated += (base_annual_expense * survivor_ratio) * ((1 + inflation_rate) ** y)
                
            pension_monthly_survivor = st.number_input("遺族年金見込み (月/万円)", 0, 30, 10)
            current_insurance = st.number_input("既加入の死亡保障 (万円)", 0, 10000, 0, step=100)
            
            total_pension = pension_monthly_survivor * 12 * years_needed
            total_prepared = current_asset + total_pension + current_insurance
            shortfall = total_needed_inflated - total_prepared

        with c2:
            st.markdown("#### 📊 診断結果")
            st.write(f"現在の生活費基準: **{base_annual_expense * survivor_ratio:,.0f} 万円/年**")
            st.write(f"インフレ考慮後の必要総額: **{total_needed_inflated:,.0f} 万円**")
            st.caption(f"※インフレ率 {inflation_rate*100}% で計算。将来のパン1個の値段も上がっているため、多めの準備が必要です。")
            
            if shortfall > 0:
                st.error(f"不足額: **{shortfall:,.0f} 万円**")
                st.write("これが新たに必要な死亡保障額です。")
            else:
                st.success(f"十分な備えがあります (余剰: {abs(shortfall):,.0f} 万円)")

    with tab3:
        st.subheader("詳細データ")
        format_dict = {"名目資産(額面)": "{:,.0f}", "実質資産(購買力)": "{:,.0f}", "収入": "{:,.0f}", "支出": "{:,.0f}"}
        st.dataframe(df_result.style.format(format_dict), use_container_width=True)
        
        # CSVダウンロード (utf-8-sigで文字化け防止)
        csv = df_result.to_csv(index=False).encode('utf-8-sig')
        st.download_button("📥 CSVダウンロード", csv, "simulation_pro.csv", "text/csv")

except Exception as e:
    st.error("エラーが発生しました。入力値を確認してください。")
