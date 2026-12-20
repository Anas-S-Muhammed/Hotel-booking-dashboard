"""Streamlit reference dashboard. Run: python -m streamlit run app.py."""
import streamlit as st
import pandas as pd
from analytics import ROOT, DATA, MONTHS, load_data, filter_data, kpis, build_charts, sensitivity

st.set_page_config(page_title='Hotel Booking Analytics',page_icon='🏨',layout='wide')
PAGES=['Executive Overview','Booking Demand','Cancellation Analysis','Revenue and Pricing','Customer Analysis','Data Quality']
@st.cache_data(show_spinner='Loading booking data...')
def cached_data(): return load_data(DATA)
@st.cache_data
def read_audit(sheet): return pd.read_excel(ROOT/'documentation'/'eda_summary_tables.xlsx',sheet_name=sheet)
@st.cache_data
def csv_export(df): return df.to_csv(index=False).encode('utf-8')

def reset():
    for key in list(st.session_state):
        if key.startswith('flt_'): del st.session_state[key]

try: raw=cached_data()
except Exception as e:
    st.error(f'Unable to load cleaned CSV: {e}'); st.stop()

with st.sidebar:
    st.title('Hotel Analytics')
    st.caption('CCS3133 • Tourism & Hospitality')
    page=st.radio('Navigation',PAGES)
    st.divider()
    st.subheader('Filters')
    st.button('Reset all filters',on_click=reset,use_container_width=True)
    choices={}
    for column,label,options in [
        ('hotel','Hotel type',sorted(raw.hotel.unique())),
        ('arrival_date_year','Arrival year',sorted(raw.arrival_date_year.unique())),
        ('arrival_date_month','Arrival month',MONTHS),
        ('market_segment','Market segment',sorted(raw.market_segment.unique())),
        ('deposit_type','Deposit type',sorted(raw.deposit_type.unique())),
        ('country_name','Country of origin',sorted(raw.country_name.unique())),
        ('customer_type','Customer type',sorted(raw.customer_type.unique()))]:
        selected=st.multiselect(label,options,key='flt_'+column,placeholder='All')
        if selected: choices[column]=selected
    dedup=st.checkbox('Exclude exact duplicates',key='flt_dedup')
    standard=st.checkbox('Standard quality tier only',key='flt_standard')
    st.caption('An empty selection means all categories. Duplicate exclusion is a sensitivity view, not a confirmed correction.')
base=filter_data(raw,choices,standard=standard)
df=filter_data(base,dedup=dedup)
k=kpis(df)
st.title(page)
st.caption('Hotel Booking Demand • Portugal • Arrival dates July 2015–August 2017')
st.info('Coverage: 2015 (Jul–Dec) and 2017 (Jan–Aug) are partial years. Only 2016 is a complete calendar year. All trends use arrival dates, not booking creation dates.')
st.caption(f'{len(df):,} matching records of {len(raw):,} cleaned records • '+('Exact duplicates excluded' if dedup else 'Full valid view'))

def euros(value): return f'€{value:,.2f}' if value is not None else '—'

def metrics():
    values=[('Bookings',f"{k['bookings']:,}"),('Cancellation rate',f"{k['rate']:.2f}%" if k['rate'] is not None else '—'),('Average ADR',euros(k['adr'])),('Gross booking value',euros(k['gross'])),('Est. realized value',euros(k['realized'])),('Canceled booking value',euros(k['canceled_value']))]
    for i in range(0,6,3):
        for col,(label,value) in zip(st.columns(3),values[i:i+3]): col.metric(label,value)
    st.caption('Currency assumed EUR. Booking value = ADR × nights; canceled booking value is not verified financial loss. No actual payment data is available.')

if page=='Data Quality':
    st.subheader('Original preprocessing audit (fixed baseline, not filtered)')
    a,b,c,d=st.columns(4)
    a.metric('Raw rows','119,390'); b.metric('Valid rows',f'{len(raw):,}'); c.metric('Removed invalid rows','182'); d.metric('Cleaned variables',str(len(raw.columns)))
    st.dataframe(read_audit('Before_After'),hide_index=True,use_container_width=True)
    st.subheader('Duplicate sensitivity (current filters before duplicate toggle)')
    st.dataframe(sensitivity(base),hide_index=True,use_container_width=True)
    st.caption('The booking ID is a generated surrogate identifier. Identical original records may be genuine group bookings; both views are retained.')
    st.subheader('Cleaning decisions')
    st.dataframe(read_audit('Cleaning_Log'),hide_index=True,use_container_width=True)
    with st.expander('Data dictionary: all 86 variables'):
        st.dataframe(read_audit('Data_Dictionary'),hide_index=True,use_container_width=True)
else:
    metrics()
    if df.empty:
        st.warning('No records match these filters. Change selections or reset the filters.')
    else:
        descriptions={
          'Executive Overview':'Compare overall booking volume, cancellation and estimated room value.',
          'Booking Demand':'Explore arrival seasonality, booking lead time and stay patterns.',
          'Cancellation Analysis':'Compare cancellation rates and associations; these are not causal effects.',
          'Revenue and Pricing':'Compare estimated room values and ADR. Box plots show exact quartiles and Tukey whiskers without individual outlier markers.',
          'Customer Analysis':'Compare country of origin, party composition and booking channels. Unknown country is excluded from the map only.'}
        st.subheader('Analytics'); st.write(descriptions[page])
        charts=build_charts(df,page)
        for i in range(0,len(charts),2):
            for col,fig in zip(st.columns(2),charts[i:i+2]): col.plotly_chart(fig,use_container_width=True,key=f'{page}-{i}-{fig.layout.title.text}')
        if page=='Cancellation Analysis':
            st.caption('Rates use canceled bookings divided by all bookings within each group. Small groups can produce unstable rates; inspect counts in tooltips. The unusual Non Refund result warrants investigation, not a causal conclusion.')
        if page=='Booking Demand': st.caption('Histogram intervals are aggregated for speed. Blank heatmap cells represent no matching records, not necessarily zero demand.')
        if page=='Revenue and Pricing': st.caption('Scatter plot uses a reproducible sample of at most 4,000 rows; KPIs use all matching rows.')

with st.expander('Inspect or export filtered records'):
    st.dataframe(df.head(100),hide_index=True,use_container_width=True)
    if st.checkbox('Prepare full filtered CSV for download',key='export_ready'):
        st.download_button('Download filtered CSV',data=csv_export(df),file_name='hotel_bookings_filtered.csv',mime='text/csv')
st.caption('Source: Hotel Booking Demand dataset, cleaned CSV and team EDA workbook. Educational development prototype.')
