import streamlit as st
import pandas as pd
import plotly.graph_objects as go

# ---------------------------------------------------------
# アプリ設定 & スマホ用CSSハック
# ---------------------------------------------------------
st.set_page_config(page_title="将来の家計診断 (Lite)", layout="centered")

# サイドバーのボタンを大きく、赤くするCSS
st.markdown("""
    <style>
    [data-testid="stSidebarCollapsedControl"] {
        background-color: #FF4B4B;
        color: white;
        border-radius: 10px;
        width: 50px;
        height: 50px;
        top: 10px;
        left: 10px;
        z-index: 99999;
    }
    [data-testid="stSidebarCollapsedControl"] svg {
        width: 30px !important;
        height: 30px !important;
    }
    </style>
""", unsafe_allow_html=True)

st.title('💰 将来の家計診断 (インフレ体験版)')

# スマホユーザー向けの案内
st.info("👈 **左上の赤いボタン** を押すと、年齢や年収を入力できます。")

st.markdown("""
現在の収支から、将来の資産推移をシミュレーションします。
**「物価上昇（インフレ）」の影響**も簡易的にチェックできます。
""")

# ---------------------------------------------------------
# サイドバー：入力
# ---------------------------------------------------------
st.sidebar.header("📝 データ入力")

# 1. インフレ設定
st.sidebar.subheader("1. 経済状況")
use_inflation = st.sidebar.checkbox("インフレ(年2%上昇)を考慮する", value=False)
if use_inflation:
    st.sidebar.caption("※Lite版では年2%固定で計算します。詳細設定は完全版で可能です。")

# 2. 基本情報
st.sidebar.subheader("2. 基本情報")
current_age = st.sidebar.number_input("現在の年齢", 20, 80, 35)
retire_age = st.sidebar.number_input("引退年齢", 50, 90, 65)
life_expectancy = st.sidebar.number_input("想定寿命", 70, 100, 95)
current_asset = st.sidebar.number_input("現在の貯蓄額 (万円)", 0, 50000, 300, step=50)

# 3. 収支
st.sidebar.subheader("3. 収入と支出")
monthly_income = st.sidebar.number_input("世帯の手取り月収 (万円)", 15, 200, 35)
bonus_yearly = st.sidebar.number_input("年間ボーナス手取り (万円)", 0, 500, 80)
monthly_expense = st.sidebar.number_input("月の生活費 (住居費込) (万円)", 10, 200, 20, help="現在の家賃などを含めた総額")
yearly_special_expense = st.sidebar.number_input("年間特別費 (旅行等) (万円)", 0, 500, 30)

# 4. 老後
st.sidebar.subheader("4. 老後")
pension_monthly = st.sidebar.number_input("老後の年金見込み (月額/万円)", 0, 50, 15)
retire_expense_monthly = st.sidebar.number_input("老後の生活費 (月額/万円)", 5, 100, 18)

# 5. 大きな買い物
st.sidebar.subheader("5. 大きな買い物 (住宅など)")
event_name = st.sidebar.text_input("出費の内容", "マイホーム購入")
event_cost = st.sidebar.number_input("価格 (万円)", 0, 20000, 0, step=100)

default_event_age = max(40, current_age) 
event_age = st.sidebar.number_input(
    "購入する年齢", 
    min_value=current_age, 
    max_value=90, 
    value=default_event_age
)

use_loan = False
loan_payment_yearly = 0
loan_years = 0

if event_cost > 0:
    use_loan = st.sidebar.checkbox("ローンを利用する", value=True)
    if use_loan:
        down_payment = st.sidebar.number_input("頭金 (万円)", 0, event_cost, 0, step=50)
        loan_years = st.sidebar.number_input("返済期間 (年)", 1, 35, 35)
        interest_rate = st.sidebar.number_input("金利 (%)", 0.1, 5.0, 1.5, step=0.1) / 100
        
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
    
    yearly_in_work_base = (monthly_income * 12 + bonus_yearly) * 10000
    yearly_out_work_base = (monthly_expense * 12 + yearly_special_expense) * 10000
    yearly_in_retire_base = (pension_monthly * 12) * 10000
    yearly_out_retire_base = (retire_expense_monthly * 12) * 10000
    
    loan_end_age = event_age + loan_years if use_loan else event_age
    inflation_rate = 0.02 if use_inflation else 0.0
    
    for i, age in enumerate(range(current_age, life_expectancy + 1)):
        ages.append(age)
        inflation_factor = (1 + inflation_rate) ** i
        
        # 1. 収支計算
        if age < retire_age:
            income = yearly_in_work_base 
            expense = yearly_out_work_base * inflation_factor
        else:
            income = yearly_in_retire_base
            expense = yearly_out_retire_base * inflation_factor
            
        # 2. イベント支出
        if event_cost > 0:
            if age == event_age:
                if use_loan:
                    money -= down_payment * 10000
                else:
                    money -= (event_cost * 10000)
            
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

    # グラフ設定（固定化）
    fig = go.Figure()
    color = "red" if min_asset < 0 else "green"

    fig.add_trace(go.Scatter(x=df['年齢'], y=df['資産'], fill='tozeroy', line=dict(color=color), name="資産額"))

    if event_cost > 0:
        fig.add_vline(x=event_age, line_dash="dash", line_color="gray", annotation_text=event_name)

    fig.add_hline(y=0, line_color="red")
    
    title_suffix = "(インフレ考慮あり)" if use_inflation else "(インフレ考慮なし)"
    
    fig.update_layout(
        title=f"将来の資産推移 {title_suffix}", 
        yaxis_title="資産 (万円)", 
        height=400,
        xaxis=dict(fixedrange=True),
        yaxis=dict(fixedrange=True),
        dragmode=False,
    )

    st.plotly_chart(
        fig, 
        use_container_width=True, 
        config={'displayModeBar': False, 'staticPlot': False, 'scrollZoom': False}
    )

    # 診断メッセージ
    if min_asset < 0:
        crash_age = df[df['資産'] < 0].iloc[0]['年齢']
        st.error(f"⚠️ **{crash_age}歳** で資金が尽きる可能性があります。")
        if use_inflation:
            st.caption("インフレ（物価上昇）の影響で、支出が年々膨らむためです。")
    else:
        st.success(f"今の計画なら、{life_expectancy}歳時点で **{int(final_asset):,}万円** 残る計算です。")

except Exception:
    st.error("入力データを確認してください。")

st.markdown("---")

# ---------------------------------------------------------
# リンクボタン設定 (修正箇所)
# ---------------------------------------------------------
if use_inflation:
    st.warning("📉 **インフレの威力はいかがでしたか？**")
    st.markdown("""
    年2%の物価上昇が続くと、資産は急速に目減りします。
    **「じゃあ、資産運用でカバーするには何%必要？」** といった詳細な対策は、
    完全版ツール（Excel/Python）でシミュレーションできます。
    """)
else:
    st.info("💡 **ヒント：インフレの影響**")
    st.markdown("""
    左上の **「インフレ(年2%)を考慮する」** にチェックを入れると、より現実的な厳しいシミュレーションが見られます。
    現在の日本経済では、これを無視するのは危険です。
    """)

col1, col2 = st.columns(2)

# 左：完全版コード (note)
with col1:
    st.markdown("**👇 ライフプラン・シミュレータ完全版")
    st.caption("詳細設定・CSV保存可能なPythonコード")
    st.link_button("👉 note記事へ移動", "https://note.com/gainos2015/n/n158186214bdf")

# 右：Excel版・ショップ (BASE)
with col2:
    st.markdown("👇 Excel版シミュレータ")
    st.caption("詳細なExcel版ライフプランも販売中。Excel家計簿も販売中。")
    st.link_button("👉 公式ショップへ移動", "https://sou437572.owndshop.com/")

st.caption("© 2026 GAINOS/KANGI ADVISERS Life Plan Simulator Lite")
