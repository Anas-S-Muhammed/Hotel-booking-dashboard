"""Streamlit dashboard (v2). Run: python -m streamlit run app.py."""
import streamlit as st
import pandas as pd
from analytics import (ROOT, DATA, MONTHS, load_data, filter_data, kpis, build_charts, sensitivity,
                       insights, explorer_table, explorer_chart, explorer_trend, EXPLORE_DIMENSIONS, EXPLORE_METRICS)

st.set_page_config(page_title='Hotel Booking Analytics', page_icon='🏨', layout='wide')

PAGES = ['Executive Overview', 'Booking Demand', 'Cancellation Analysis', 'Revenue and Pricing', 'Customer Analysis', 'Segment Explorer', 'Data Quality']

@st.cache_data(show_spinner='Loading booking data...')
def cached_data(): return load_data(DATA)
@st.cache_data
def read_audit(sheet): return pd.read_excel(ROOT/'documentation'/'eda_summary_tables.xlsx', sheet_name=sheet)
@st.cache_data
def csv_export(df): return df.to_csv(index=False).encode('utf-8')
@st.cache_data
def baseline_kpis(): return kpis(cached_data())

def reset():
    for key in list(st.session_state):
        if key.startswith('flt_'): del st.session_state[key]

try: raw = cached_data()
except Exception as e:
    st.error(f'Unable to load cleaned CSV: {e}'); st.stop()

with st.sidebar:
    st.title('Hotel Analytics')
    st.caption('CCS3133 • Tourism & Hospitality')
    page = st.radio('Navigation', PAGES)
    st.divider()
    st.subheader('Filters')
    st.button('Reset all filters', on_click=reset, width='stretch')
    choices = {}
    for column, label, options in [
        ('hotel','Hotel type',sorted(raw.hotel.unique())),
        ('arrival_date_year','Arrival year',sorted(raw.arrival_date_year.unique())),
        ('arrival_date_month','Arrival month',MONTHS),
        ('market_segment','Market segment',sorted(raw.market_segment.unique())),
        ('deposit_type','Deposit type',sorted(raw.deposit_type.unique())),
        ('country_name','Country of origin',sorted(raw.country_name.unique())),
        ('customer_type','Customer type',sorted(raw.customer_type.unique()))]:
        selected = st.multiselect(label, options, key='flt_'+column, placeholder='All')
        if selected: choices[column] = selected
    dedup = st.checkbox('Exclude exact duplicates', key='flt_dedup')
    standard = st.checkbox('Standard quality tier only', key='flt_standard')
    st.caption('An empty selection means all categories. Duplicate exclusion is a sensitivity view, not a confirmed correction.')

base = filter_data(raw, choices, standard=standard)
df = filter_data(base, dedup=dedup)
k = kpis(df); b = baseline_kpis()
filtered = len(df) != len(raw)

st.title(page)
st.caption('Hotel Booking Demand • Portugal • Arrival dates July 2015–August 2017')
st.info('Coverage: 2015 (Jul–Dec) and 2017 (Jan–Aug) are partial years. Only 2016 is a complete calendar year. All trends use arrival dates, not booking creation dates.')
st.caption(f'{len(df):,} matching records of {len(raw):,} cleaned records • ' + ('Exact duplicates excluded' if dedup else 'Full valid view') + (' • deltas compare against the full dataset' if filtered else ''))

def euros(v): return f'€{v:,.2f}' if v is not None else '—'
def delta(cur, ref, pct=False):
    if not filtered or cur is None or not ref: return None
    return f'{cur-ref:+.2f} pts' if pct else f'{cur/ref-1:+.1%}'

def metrics():
    rows = [
        ('Bookings', f"{k['bookings']:,}", f"{k['bookings']/len(raw):.1%} of all" if filtered else None, 'off'),
        ('Cancellation rate', f"{k['rate']:.2f}%" if k['rate'] is not None else '—', delta(k['rate'], b['rate'], True), 'inverse'),
        ('Average ADR', euros(k['adr']), delta(k['adr'], b['adr']), 'normal'),
        ('Gross booking value', euros(k['gross']), None, 'off'),
        ('Est. realized value', euros(k['realized']), None, 'off'),
        ('Canceled booking value', euros(k['canceled_value']), None, 'off')]
    for i in range(0, 6, 3):
        for col, (label, value, d, dc) in zip(st.columns(3), rows[i:i+3]): col.metric(label, value, d, delta_color=dc)
    st.caption('Currency assumed EUR. Booking value = ADR × nights; canceled booking value is not verified financial loss. No actual payment data is available.')

def render_charts(charts, tag):
    for i in range(0, len(charts), 2):
        for col, fig in zip(st.columns(2), charts[i:i+2]): col.plotly_chart(fig, width='stretch', key=f'{tag}-{i}-{fig.layout.title.text}')

if page == 'Data Quality':
    a, b_, c, d = st.columns(4)
    a.metric('Raw rows', '119,390'); b_.metric('Valid rows', f'{len(raw):,}'); c.metric('Removed invalid rows', '182'); d.metric('Cleaned variables', str(len(raw.columns)))
    st.subheader('Original preprocessing audit (fixed baseline, not filtered)')
    st.dataframe(read_audit('Before_After'), hide_index=True, width='stretch')
    st.subheader('Duplicate sensitivity (current filters before duplicate toggle)')
    st.dataframe(sensitivity(base), hide_index=True, width='stretch')
    st.caption('The booking ID is a generated surrogate identifier. Identical original records may be genuine group bookings; both views are retained.')
    st.subheader('Cleaning decisions')
    st.dataframe(read_audit('Cleaning_Log'), hide_index=True, width='stretch')
    with st.expander('Data dictionary: all 86 variables'):
        st.dataframe(read_audit('Data_Dictionary'), hide_index=True, width='stretch')
else:
    metrics()
    if df.empty:
        st.warning('No records match these filters. Change selections or reset the filters.')
    elif page == 'Segment Explorer':
        st.write('Pick any dimension and metric to rank groups. Everything respects the sidebar filters.')
        c1, c2, c3, c4 = st.columns([2, 2, 1.3, 1.3])
        dim_label = c1.selectbox('Group by', list(EXPLORE_DIMENSIONS))
        met_label = c2.selectbox('Metric', list(EXPLORE_METRICS), index=1)
        top = c3.slider('Show top', 5, 30, 15)
        minn = c4.number_input('Min. bookings', 1, 5000, 100, step=50, help='Hides small groups so rates are not misleading.')
        key, metric = EXPLORE_DIMENSIONS[dim_label], EXPLORE_METRICS[met_label]
        g = explorer_table(df, key, minn)
        if g.empty: st.warning('No group meets the minimum booking count. Lower it.')
        else:
            left, right = st.columns(2)
            left.plotly_chart(explorer_chart(g, key, metric, top), width='stretch', key='ex-bar')
            right.plotly_chart(explorer_trend(df[df[key].isin(g[key])], key, metric), width='stretch', key='ex-trend')
            show = g.sort_values(metric, ascending=False).rename(columns={key: dim_label, 'bookings': 'Bookings', 'canceled': 'Canceled', 'adr': 'Avg ADR (€)', 'gross': 'Gross value (€)', 'realized': 'Realized value (€)', 'canceled_value': 'Canceled value (€)', 'cancel_rate': 'Cancel rate (%)'})
            st.dataframe(show, hide_index=True, width='stretch', column_config={'Cancel rate (%)': st.column_config.ProgressColumn(format='%.1f%%', min_value=0, max_value=100), 'Avg ADR (€)': st.column_config.NumberColumn(format='€%.2f'), 'Gross value (€)': st.column_config.NumberColumn(format='€%,.0f'), 'Realized value (€)': st.column_config.NumberColumn(format='€%,.0f'), 'Canceled value (€)': st.column_config.NumberColumn(format='€%,.0f')})
            st.caption('Associations only, not causal effects. Small groups give unstable rates.')
    else:
        if page == 'Executive Overview':
            st.subheader('Key insights')
            ins = insights(df)
            for i in range(0, len(ins), 3):
                for col, (icon, title, text) in zip(st.columns(3), ins[i:i+3]):
                    with col.container(border=True):
                        st.markdown(f'**{title}**'); st.write(text)
        descriptions = {
          'Executive Overview':'Compare overall booking volume, cancellation and estimated room value.',
          'Booking Demand':'Explore arrival seasonality, booking lead time and stay patterns.',
          'Cancellation Analysis':'Compare cancellation rates and associations; these are not causal effects.',
          'Revenue and Pricing':'Compare estimated room values and ADR. Box plots show exact quartiles and Tukey whiskers without individual outlier markers.',
          'Customer Analysis':'Compare country of origin, party composition and booking channels. Unknown country is excluded from the map only.'}
        st.subheader('Analytics'); st.write(descriptions[page])
        render_charts(build_charts(df, page), page)
        notes = {'Cancellation Analysis':'Rates use canceled bookings divided by all bookings within each group. Small groups can produce unstable rates; inspect counts in tooltips. The unusual Non Refund result warrants investigation, not a causal conclusion.',
                 'Booking Demand':'Histogram intervals are aggregated for speed. Blank heatmap cells represent no matching records, not necessarily zero demand.',
                 'Revenue and Pricing':'Scatter plot uses a reproducible sample of at most 4,000 rows; KPIs use all matching rows.'}
        if page in notes: st.caption(notes[page])

with st.expander('Inspect or export filtered records'):
    st.dataframe(df.head(100), hide_index=True, width='stretch')
    if st.checkbox('Prepare full filtered CSV for download', key='export_ready'):
        st.download_button('Download filtered CSV', data=csv_export(df), file_name='hotel_bookings_filtered.csv', mime='text/csv')
st.caption('Source: Hotel Booking Demand dataset, cleaned CSV and team EDA workbook. Educational development prototype.')
