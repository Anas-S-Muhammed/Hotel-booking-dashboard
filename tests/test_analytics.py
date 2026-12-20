import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pytest
from analytics import load_data,filter_data,kpis,build_charts,sensitivity,group

@pytest.fixture(scope='module')
def df(): return load_data()

def test_data(df):
    assert df.shape==(119208,86)
    assert df.isna().sum().sum()==0
    assert df.booking_id.is_unique
    assert df.arrival_date.min().strftime('%Y-%m-%d')=='2015-07-01'
    assert df.arrival_date.max().strftime('%Y-%m-%d')=='2017-08-31'

def test_baseline(df):
    k=kpis(df)
    assert k['canceled']==44198
    assert k['rate']==pytest.approx(37.0764,abs=.001)
    assert k['gross']==pytest.approx(42708813.15)
    assert k['realized']==pytest.approx(25986976.03)
    assert k['canceled_value']==pytest.approx(16721837.12)
    assert k['gross']==pytest.approx(k['realized']+k['canceled_value'])

def test_filter(df):
    city=filter_data(df,{'hotel':['City Hotel']}); assert len(city)==79162
    res=filter_data(df,{'hotel':['Resort Hotel'],'arrival_date_year':[2016]},dedup=True,standard=True)
    assert len(res)>0 and res.hotel.eq('Resort Hotel').all() and res.arrival_date_year.eq(2016).all()
    assert res.is_exact_duplicate.eq(0).all() and res.data_quality_tier.eq('Standard').all()
    assert len(filter_data(df))==len(df)

def test_sensitivity(df):
    d=filter_data(df,dedup=True); assert len(d)==87228
    assert kpis(d)['rate']==pytest.approx(27.52,abs=.01)
    assert len(filter_data(df,standard=True))==118298
    assert sensitivity(df).Bookings.tolist()==[119208,87228]

def test_empty(df):
    d=filter_data(df,{'hotel':['absent']}); assert kpis(d)['rate'] is None
    assert build_charts(d,'Executive Overview')==[]

def test_group(df):
    assert group(df,'hotel').bookings.sum()==len(df)

@pytest.mark.parametrize('page',['Executive Overview','Booking Demand','Cancellation Analysis','Revenue and Pricing','Customer Analysis'])
def test_figures(df,page):
    charts=build_charts(df,page); assert len(charts)==6
    for f in charts: assert len(f.to_json())>100

@pytest.mark.parametrize('page',['Executive Overview','Booking Demand','Cancellation Analysis','Revenue and Pricing','Customer Analysis'])
def test_single_record_figures(df,page):
    charts=build_charts(df.iloc[:1],page); assert len(charts)==6
    for f in charts: assert len(f.to_json())>100
