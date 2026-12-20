"""Data and chart logic for the CCS3133 learning prototype."""
from pathlib import Path
import pandas as pd
import plotly.express as px

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data' / 'hotel_bookings_clean.csv'
HOTEL_COLORS = {'City Hotel':'#2563a4','Resort Hotel':'#0d9488'}
STATUS_COLORS = {'Not Canceled':'#0d9488','Canceled':'#d55b50'}
MONEY = ['estimated_gross_value','realized_revenue','lost_revenue_canceled']
MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December']

def load_data(path=DATA):
    df = pd.read_csv(path, low_memory=False)
    df['arrival_date'] = pd.to_datetime(df['arrival_date'], errors='raise')
    # Memory diet so the app fits comfortably on free hosting tiers (~1 GB).
    for c in df.select_dtypes(include=['object', 'string']).columns:
        if c != 'booking_id' and df[c].nunique() < 300: df[c] = df[c].astype('category')
    for c in df.select_dtypes(include='integer').columns:
        df[c] = pd.to_numeric(df[c], downcast='integer')
    return df

def filter_data(df, choices=None, dedup=False, standard=False):
    mask = pd.Series(True, index=df.index)
    for column, values in (choices or {}).items():
        mask &= df[column].isin(values)
    if dedup: mask &= df['is_exact_duplicate'].eq(0)
    if standard: mask &= df['data_quality_tier'].eq('Standard')
    return df.loc[mask]

def kpis(df):
    n = len(df)
    return {'bookings':n, 'canceled':int(df.is_canceled.sum()), 'rate':100*df.is_canceled.mean() if n else None,
            'adr':df.adr.mean() if n else None, 'gross':df.estimated_gross_value.sum(),
            'realized':df.realized_revenue.sum(), 'canceled_value':df.lost_revenue_canceled.sum()}

def group(df, keys):
    g = df.groupby(keys, observed=True, dropna=False).agg(bookings=('booking_id','size'), canceled=('is_canceled','sum'),
        adr=('adr','mean'), gross=('estimated_gross_value','sum'), realized=('realized_revenue','sum'),
        canceled_value=('lost_revenue_canceled','sum')).reset_index()
    g['cancel_rate'] = g['canceled'] / g['bookings'] * 100
    return g

def monthly(df):
    return group(df, ['arrival_year_month','hotel']).sort_values('arrival_year_month')

def sensitivity(df):
    rows=[]
    for name, subset in [('All matching rows',df),('Exact duplicates excluded',filter_data(df,dedup=True))]:
        k=kpis(subset)
        rows.append({'View':name,'Bookings':k['bookings'],'Cancellation rate (%)':k['rate']})
    return pd.DataFrame(rows)

def style(fig, title=None, percent=False):
    fig.update_layout(title=title, template='plotly_white', height=350, margin=dict(l=15,r=15,t=50,b=15),
        font=dict(family='Arial',size=12,color='#23364b'), legend_title_text='', hoverlabel=dict(namelength=-1))
    if percent: fig.update_yaxes(range=[0,100], ticksuffix='%')
    return fig

def time_chart(df, field='bookings'):
    labels={'bookings':'Bookings','realized':'Estimated realized value (€)','adr':'Average ADR (€)'}
    m=monthly(df)
    return style(px.line(m,x='arrival_year_month',y=field,color='hotel',markers=True,color_discrete_map=HOTEL_COLORS,
        labels={'arrival_year_month':'Arrival month',field:labels[field]}),f'Monthly {labels[field].lower()}')

def category_bar(df, key, field='bookings', title=None, top=None):
    labels={'bookings':'Bookings','cancel_rate':'Cancellation rate (%)','realized':'Estimated realized value (€)','adr':'Average ADR (€)'}
    g=group(df,key).sort_values(field,ascending=False)
    if top: g=g.head(top)
    fig=px.bar(g,x=key,y=field,hover_data={'bookings':True,'canceled':True,'cancel_rate':':.2f'},
        labels={key:key.replace('_',' ').title(),field:labels[field]},color_discrete_sequence=['#2563a4'])
    return style(fig,title or f'{labels[field]} by {key.replace("_"," ")}',field=='cancel_rate')

def donut(df,key,title):
    g=group(df,key)
    colors=HOTEL_COLORS if key=='hotel' else None
    return style(px.pie(g,names=key,values='bookings',hole=.55,color=key,color_discrete_map=colors),title)

def value_chart(df):
    g=group(df,'hotel').melt(id_vars='hotel',value_vars=['realized','canceled_value'],var_name='Status',value_name='Value (€)')
    g['Status']=g.Status.map({'realized':'Estimated realized value','canceled_value':'Canceled booking value'})
    return style(px.bar(g,x='hotel',y='Value (€)',color='Status',barmode='stack',color_discrete_sequence=['#0d9488','#d55b50']), 'Estimated booking value by hotel')

def heatmap(df):
    g=df.groupby(['arrival_date_year','arrival_month_num']).size().unstack()
    g=g.reindex(columns=range(1,13))
    import plotly.graph_objects as go
    fig=go.Figure(go.Heatmap(z=g.to_numpy(dtype=float),x=[m[:3] for m in MONTHS],y=g.index.astype(str).tolist(),colorscale='Blues',hoverongaps=False,colorbar=dict(title='Bookings')))
    return style(fig,'Booking volume by arrival year and month (blank = no observations)')

def histogram(df, key, title, by_status=False):
    # Preaggregate into fixed bins rather than transfer all rows to the browser.
    import numpy as np
    bins={'lead_time':list(range(0,751,15)), 'total_nights':list(range(0,71,2)), 'adr':list(range(0,521,10))}[key]
    bins[-1]=max(bins[-1],float(df[key].max())+1)
    x=df.assign(Bin=pd.cut(df[key],bins=bins,right=False,include_lowest=True))
    by=['Bin','booking_status'] if by_status else ['Bin']
    g=x.groupby(by,observed=True).size().rename('Bookings').reset_index()
    g['Interval']=g.Bin.astype(str)
    g['Bin start']=g.Bin.map(lambda a:a.left).astype(float)
    fig=px.bar(g.sort_values('Bin start'),x='Interval',y='Bookings',color='booking_status' if by_status else None,
        color_discrete_map=STATUS_COLORS if by_status else None,labels={'Interval':key.replace('_',' ').title()+' interval'},barmode='stack')
    fig.update_layout(bargap=0.03)
    return style(fig,title)

def box_chart(df,key,by,title):
    # Exact quartiles and Tukey fences; no per-record payload.
    import plotly.graph_objects as go
    fig=go.Figure()
    for name,g in df.groupby(by,observed=True):
        x=g[key]; q1,med,q3=x.quantile([.25,.5,.75]); iqr=q3-q1
        lo=x[x>=q1-1.5*iqr].min(); hi=x[x<=q3+1.5*iqr].max()
        fig.add_trace(go.Box(name=str(name),q1=[q1],median=[med],q3=[q3],lowerfence=[lo],upperfence=[hi],boxpoints=False))
    fig.update_yaxes(title_text=key.replace('_',' ').title()+(' (€)' if key=='adr' else ' (days)' if key=='lead_time' else ''))
    fig.update_layout(showlegend=False)
    return style(fig,title)

def scatter(df):
    s=df.sample(min(4000,len(df)),random_state=42)
    f=px.scatter(s,x='lead_time',y='adr',color='hotel',opacity=.45,color_discrete_map=HOTEL_COLORS,
        labels={'lead_time':'Lead time (days)','adr':'ADR (€)'},hover_data=['booking_status','total_nights'])
    return style(f,f'Lead time versus ADR (sample: {len(s):,} matching bookings)')

def lead_rate(df):
    g=group(df,['lead_time_bin','lead_time_bin_order']).sort_values('lead_time_bin_order')
    return style(px.line(g,x='lead_time_bin',y='cancel_rate',markers=True,hover_data=['bookings'],labels={'lead_time_bin':'Lead time','cancel_rate':'Cancellation rate (%)'}),'Cancellation rate by lead time',True)

def correlation(df):
    columns=['lead_time','previous_cancellations','days_in_waiting_list','adr','total_guests','total_nights','previous_bookings_not_canceled','is_repeated_guest','booking_changes','required_car_parking_spaces','total_of_special_requests']
    g=df[columns+['is_canceled']].corr()['is_canceled'].drop('is_canceled').dropna().sort_values().rename('Pearson r').rename_axis('Variable').reset_index()
    g['Variable']=g.Variable.str.replace('_',' ')
    if g.empty:
        import plotly.graph_objects as go
        fig=go.Figure(); fig.add_annotation(text='Insufficient variation for correlation',showarrow=False)
        return style(fig,'Numeric associations with cancellation')
    return style(px.bar(g,x='Pearson r',y='Variable',orientation='h',color_discrete_sequence=['#0d9488']),'Numeric associations with cancellation (not causal)')

def world_map(df):
    g=group(df,['country','country_name']); g=g[g.country.ne('UNK')]
    return style(px.choropleth(g,locations='country',locationmode='ISO-3',color='bookings',hover_name='country_name',hover_data={'country':False,'cancel_rate':':.2f'},color_continuous_scale='Blues'), 'Bookings by country of origin (unknown excluded)')

def build_charts(df,page):
    if df.empty: return []
    if page=='Executive Overview':
        return [time_chart(df),donut(df,'hotel','Booking share by hotel'),category_bar(df,'hotel','cancel_rate'),value_chart(df),category_bar(df,'country_name',title='Top 10 countries by bookings',top=10),time_chart(df,'realized'),
                volume_vs_cancel(df),seasonality(df)]
    if page=='Booking Demand':
        return [time_chart(df),heatmap(df),histogram(df,'lead_time','Lead time distribution'),histogram(df,'total_nights','Stay length distribution'),category_bar(df,'market_segment'),donut(df,'stay_category','Stay length categories')]
    if page=='Cancellation Analysis':
        return [category_bar(df,'market_segment','cancel_rate'),category_bar(df,'deposit_type','cancel_rate'),lead_rate(df),box_chart(df,'lead_time','booking_status','Lead time by booking status'),category_bar(df,'customer_type','cancel_rate'),correlation(df)]
    if page=='Revenue and Pricing':
        return [time_chart(df,'realized'),histogram(df,'adr','ADR distribution'),box_chart(df,'adr','hotel','ADR by hotel'),category_bar(df,'market_segment','realized'),scatter(df),time_chart(df,'adr')]
    if page=='Customer Analysis':
        return [world_map(df),category_bar(df,'country_name',title='Top 15 countries by bookings',top=15),donut(df,'customer_type','Customer type distribution'),category_bar(df,'party_type'),donut(df,'guest_loyalty','New versus returning guests'),category_bar(df,'distribution_channel','cancel_rate')]
    return []


# ---------------------------------------------------------------- v2 additions
def volume_vs_cancel(df):
    """Monthly bookings (bars) with the cancellation rate (line) on a second axis."""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    g=group(df,'arrival_year_month').sort_values('arrival_year_month')
    fig=make_subplots(specs=[[{'secondary_y':True}]])
    fig.add_bar(x=g.arrival_year_month.astype(str),y=g.bookings,name='Bookings',marker_color='#2563a4',opacity=.35,secondary_y=False)
    fig.add_scatter(x=g.arrival_year_month.astype(str),y=g.cancel_rate,name='Cancellation rate',mode='lines+markers',line=dict(color='#d55b50',width=3),secondary_y=True)
    fig.update_yaxes(title_text='Bookings',secondary_y=False)
    fig.update_yaxes(title_text='Cancellation rate (%)',ticksuffix='%',rangemode='tozero',secondary_y=True)
    fig.update_layout(legend=dict(orientation='h',y=1.12,x=0))
    return style(fig,'Monthly volume versus cancellation rate')

def seasonality(df):
    """Average ADR by calendar month and hotel: the price seasonality curve."""
    g=group(df,['arrival_month_num','hotel']).sort_values('arrival_month_num')
    g['Month']=g.arrival_month_num.map(lambda m:MONTHS[int(m)-1][:3])
    fig=px.line(g,x='Month',y='adr',color='hotel',markers=True,color_discrete_map=HOTEL_COLORS,labels={'adr':'Average ADR (€)'},hover_data={'bookings':True})
    fig.update_xaxes(categoryorder='array',categoryarray=[m[:3] for m in MONTHS])
    return style(fig,'Price seasonality: average ADR by calendar month')

EXPLORE_DIMENSIONS={
    'Market segment':'market_segment','Distribution channel':'distribution_channel','Deposit type':'deposit_type',
    'Customer type':'customer_type','Country of origin':'country_name','Meal plan':'meal_label','Reserved room type':'reserved_room_type',
    'Lead-time band':'lead_time_bin','ADR band':'adr_band','Stay length':'stay_category','Party type':'party_type',
    'Arrival weekday':'arrival_day_of_week','Arrival quarter':'arrival_quarter','Guest loyalty':'guest_loyalty','Hotel':'hotel'}
EXPLORE_METRICS={'Bookings':'bookings','Cancellation rate (%)':'cancel_rate','Average ADR (€)':'adr','Est. realized value (€)':'realized','Canceled booking value (€)':'canceled_value'}

def explorer_table(df,key,min_bookings=1):
    g=group(df,key); g=g[g.bookings>=min_bookings]
    return g

def explorer_chart(g,key,metric,top=15):
    inv={v:k for k,v in EXPLORE_METRICS.items()}
    g=g.sort_values(metric,ascending=False).head(top).iloc[::-1]
    fig=px.bar(g,x=metric,y=key,orientation='h',color=metric,color_continuous_scale=['#cfe9e6','#0d9488'],
        hover_data={'bookings':True,'canceled':True,'cancel_rate':':.2f','adr':':.2f'},labels={metric:inv[metric],key:key.replace('_',' ').title()})
    fig.update_coloraxes(showscale=False)
    fig.update_layout(height=max(320,26*len(g)+110))
    return style(fig,f'{inv[metric]} by {key.replace("_"," ")}',False)

def explorer_trend(df,key,metric,top=5):
    inv={v:k for k,v in EXPLORE_METRICS.items()}
    names=df[key].value_counts().head(top).index
    g=group(df[df[key].isin(names)],[key,'arrival_year_month']).sort_values('arrival_year_month')
    fig=px.line(g,x='arrival_year_month',y=metric,color=key,markers=True,labels={'arrival_year_month':'Arrival month',metric:inv[metric],key:key.replace('_',' ').title()})
    return style(fig,f'{inv[metric]} over time: top {len(names)} by bookings')

def insights(df,baseline=None,min_group=500):
    """Plain-language observations computed from the filtered data. Descriptive, never causal."""
    out=[]
    if df.empty: return out
    m=group(df,'arrival_month_num'); top=m.loc[m.bookings.idxmax()]
    out.append(('','Peak arrival month',f"{MONTHS[int(top.arrival_month_num)-1]} brings the most bookings ({int(top.bookings):,}, {top.bookings/len(df):.1%} of the filtered total)."))
    seg=group(df,'market_segment'); seg=seg[seg.bookings>=min_group]
    if len(seg)>1:
        hi=seg.loc[seg.cancel_rate.idxmax()]; lo=seg.loc[seg.cancel_rate.idxmin()]
        out.append(('','Cancellation spread',f"Among segments with {min_group}+ bookings, '{hi.market_segment}' has the highest cancellation rate ({hi.cancel_rate:.1f}%) and '{lo.market_segment}' the lowest ({lo.cancel_rate:.1f}%)."))
    dep=group(df,'deposit_type'); dep=dep[dep.bookings>=min_group]
    if 'Non Refund' in dep.deposit_type.astype(str).values:
        r=dep[dep.deposit_type.astype(str)=='Non Refund'].iloc[0]
        out.append(('','Non-refundable deposits',f"Non Refund bookings show a {r.cancel_rate:.1f}% cancellation rate across {int(r.bookings):,} bookings. This is counter-intuitive and worth investigating before drawing conclusions."))
    long=df[df.lead_time>180]
    if len(long)>=min_group:
        out.append(('','Long lead times',f"{len(long)/len(df):.1%} of bookings are made 180+ days ahead; {long.is_canceled.mean():.1%} of them cancel versus {df[df.lead_time<=180].is_canceled.mean():.1%} for shorter lead times."))
    h=group(df,'hotel')
    if len(h)==2:
        a,b=h.sort_values('adr',ascending=False).iloc[0],h.sort_values('adr',ascending=False).iloc[1]
        out.append(('','Price gap',f"{a.hotel} averages €{a.adr:,.2f} ADR versus €{b.adr:,.2f} at {b.hotel} (+{a.adr/b.adr-1:.0%})."))
    c=group(df,'country_name').sort_values('bookings',ascending=False)
    if len(c):
        t=c.iloc[0]; out.append(('','Top origin market',f"{t.country_name} supplies {t.bookings/len(df):.1%} of bookings; the top 5 countries together supply {c.head(5).bookings.sum()/len(df):.1%}."))
    return out
