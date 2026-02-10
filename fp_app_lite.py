import streamlit as st
import pandas as pd
import plotly.graph_objects as go

# ---------------------------------------------------------
# アプリ設定
# ---------------------------------------------------------
st.set_page_config(page_title="簡易ライフプラン診断 (Lite)", layout="centered")

st.title('💰 簡易ライフプラン診断')
st.markdown("""
現在の収支から、将来の資産推移を**3分で簡易シミュレーション**します。
大きな買い物（住宅・車）のローン計算も可能です。
""")

# ---------------------------------------------------------
# サイドバー：入力
# ---------------------------------------------------------
st.sidebar.header("📝 データ入力")

st.sidebar.subheader("1. 基本情報")
# 現在の年齢
current_age = st.sidebar.number_input("現在の年齢", 20, 80, 35)
retire_age = st.sidebar.number_input("引退年齢", 50, 90, 65)
life_expectancy = st.sidebar.number_input("想定寿命", 70, 100, 95)
current_asset = st.sidebar.number_input("現在の貯蓄額 (万円)", 0, 50000, 300, step=50)

st.sidebar.subheader("2. 収入と支出")
monthly_income = st.sidebar.number_input("世帯の手取り月収 (万円)", 15, 200, 35)
bonus_yearly = st.sidebar.number_input("年間ボーナス手取り (万円)", 0, 500, 80)
monthly_expense = st.sidebar.number_input("月の生活費 (住居費込) (万円)", 10, 200, 20, help="現在の家賃などを含めた総額")
yearly_special_expense = st.sidebar.number_input("年間特別費 (旅行等) (万円)", 0, 500, 30)

st.sidebar.subheader("3. 老後")
pension_monthly = st.sidebar.number_input("老後の年金見込み (月額/万円)", 0, 50, 15)
retire_expense_monthly = st.sidebar.number_input("老後の生活費 (月額/万円)", 5, 100, 18)

# --- ここを修正（エラー回避） ---
st.sidebar.subheader("4. 大きな買い物 (住宅など)")
event_name = st.sidebar.text_input("出費の内容", "マイホーム購入")
event_cost = st.sidebar.number_input("価格 (万円)", 0, 20000, 0, step=100)

# デフォルト値を「現在の年齢」に合わせて動的に変更する（エラー回避の肝）
default_event_age = max(40, current_age) 

event_age = st.sidebar.number_input(
    "購入する年齢", 
    min_value=current_age, # 現在の年齢より下にはできないように制限
    max_value=90, 
    value=default_event_age # 初期値を自動調整
)

# 念のためのチェック（万が一の入力ミス用）
if event_age < current_age:
    st.warning("⚠️ 購入する年齢は、現在の年齢より後に設定してください。")
    st.stop() # ここで処理を止めて、英語のエラーを防ぐ

use_loan = False
loan_payment_yearly = 0
loan_years = 0

if event_cost > 0:
    use_loan = st.sidebar.checkbox("ローンを利用する", value=True)
    if use_loan:
        down_payment = st.sidebar.number_input("頭金 (万円)", 0, event_cost, 0, step=50)
        loan_years = st.sidebar.number_input("返済期間 (年)", 1, 35, 35)
        interest_rate = st.sidebar.number_input("金利 (%)", 0.1, 5.0, 1.5, step=0.1) / 100
        
        # 簡易PMT計算
        principal = (event_cost - down_payment) * 10000
        if interest_rate > 0:
            loan_payment_yearly = principal * interest_rate * (1 + interest_rate)**loan_years / ((1 + interest_rate)**loan_years - 1)
        else:
            loan_payment_yearly = principal / loan_years
    else:
        down_payment = event_cost 

# ---------------------------------------------------------
# 計算ロジック
# ---------------------------------------------------------
def run_lite_simulation():
    ages = []
    assets = []
    
    money = current_asset * 10000
    
    # 年単位の収支 (万円 -> 円)
    yearly_in_work = (monthly_income * 12 + bonus_yearly) * 10000
    yearly_out_work = (monthly_expense * 12 + yearly_special_expense) * 10000
    
    yearly_in_retire = (pension_monthly * 12) * 10000
    yearly_out_retire = (retire_expense_monthly * 12) * 10000
    
    # ローン終了年齢
    loan_end_age = event_age + loan_years if use_loan else event_age
    
    for age in range(current_age, life_expectancy + 1):
        ages.append(age)
        
        # 1. 基本収支
        if age < retire_age:
            income = yearly_in_work
            expense = yearly_out_work
        else:
            income = yearly_in_retire
            expense = yearly_out_retire
            
        # 2. イベント支出
        if event_cost > 0:
            # 購入年に頭金支払い
            if age == event_age:
                if use_loan:
                    money -= down_payment * 10000
                else:
                    money -= event_cost * 10000
            
            # ローン返済
            if use_loan and age >= event_age and age < loan_end_age:
                expense += loan_payment_yearly
            
        # 3. 資産増減
        balance = income - expense
        money += balance
        assets.append(money / 10000)
        
    return pd.DataFrame({"年齢": ages, "資産": assets})

# ---------------------------------------------------------
# メイン画面
# ---------------------------------------------------------
try:
    df = run_lite_simulation()
    final_asset = df.iloc[-1]['資産']
    min_asset = df['資産'].min()

    # グラフ
    fig = go.Figure()
    color = "red" if min_asset < 0 else "green"

    # 資産推移
    fig.add_trace(go.Scatter(x=df['年齢'], y=df['資産'], fill='tozeroy', line=dict(color=color), name="資産額"))

    # イベント発生点
    if event_cost > 0:
        fig.add_vline(x=event_age, line_dash="dash", line_color="gray", annotation_text=event_name)

    fig.add_hline(y=0, line_color="red")
    fig.update_layout(title="将来の資産推移 (インフレ考慮なし)", yaxis_title="資産 (万円)", height=400)

    st.plotly_chart(fig, use_container_width=True)

    # 診断メッセージ
    if min_asset < 0:
        crash_age = df[df['資産'] < 0].iloc[0]['年齢']
        st.error(f"⚠️ **{crash_age}歳** で資金が尽きる可能性があります。ローンや予算の見直しが必要です。")
    else:
        st.success(f"今の計画なら、{life_expectancy}歳時点で **{int(final_asset):,}万円** 残る計算です。")

except Exception as e:
    # 万が一その他のエラーが起きても日本語で表示
    st.error("入力データを確認してください。年齢の設定などに矛盾がある可能性があります。")

st.markdown("---")

# CTA (Pro版への誘導)
st.warning("🚨 **この診断の注意点**")
st.markdown(f"""
このツールは、**「インフレ（物価上昇）」** や **「変動金利」** を考慮していません。
また、**「住宅購入後の維持費（修繕・税）」** も含まれていません。

実際の人生では、**物価が上がると生活費が膨らみ、思ったより早く資金が尽きる** リスクがあります。
より正確な「インフレ対応版」で、安全性を再確認することをお勧めします。
""")

col1, col2 = st.columns(2)
with col1:
    st.info("📊 **自分で詳しく分析したい**")
    st.markdown("**【完全版ツール (note)】**\n\nインフレ対応・CSV保存・詳細計算機能付き")
    st.link_button("👉 完全版を入手する", "https://note.com/")

with col2:
    st.success("👨‍💼 **プロに相談したい**")
    st.markdown("**【オンライン家計相談】**\n\nあなた専用のプラン作成・家計改善アドバイス")
    st.link_button("👉 個別相談を予約", "https://your-site.com/")

st.caption("© 2026 Life Plan Simulator Lite")