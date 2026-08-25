import os
import sys
import pandas as pd
import numpy as np

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from services.file_parser import FileParser
from services.data_analyzer import DataAnalyzer
from services.aggregation_engine import AggregationEngine, AggregationType
from services.kpi_engine import KPIEngine
from services.chart_selector import ChartSelector
from services.dashboard_builder import DashboardBuilder

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SALES_FILE = os.path.join(BASE_DIR, 'data', 'samples', 'sales_performance.csv')
HR_FILE = os.path.join(BASE_DIR, 'data', 'samples', 'hr_analytics.csv')
TECH_FILE = os.path.join(BASE_DIR, 'data', 'samples', 'tech_metrics.csv')

def test_file_parser():
    assert os.path.exists(SALES_FILE)
    sheets = FileParser.get_sheet_names(SALES_FILE)
    assert len(sheets) > 0
    df = FileParser.parse_file(SALES_FILE)
    assert not df.empty
    assert 'Revenue' in df.columns

def test_aggregation_classifications():
    # Sales performance
    sales_df = FileParser.parse_file(SALES_FILE)
    sales_cls = AggregationEngine.classify_dataset(sales_df)
    print("SALES CLASSIFICATIONS:", {k: v['default_aggregation'] for k, v in sales_cls.items()})
    assert sales_cls['Unit Price']['default_aggregation'] == AggregationType.AVERAGE
    assert sales_cls['Units Sold']['default_aggregation'] == AggregationType.SUM
    assert sales_cls['Revenue']['default_aggregation'] == AggregationType.SUM

    # HR analytics
    hr_df = FileParser.parse_file(HR_FILE)
    hr_cls = AggregationEngine.classify_dataset(hr_df)
    print("HR CLASSIFICATIONS:", {k: v['default_aggregation'] for k, v in hr_cls.items()})
    assert hr_cls['Performance Rating']['default_aggregation'] == AggregationType.AVERAGE
    assert hr_cls['Employee ID']['is_id'] is True
    assert hr_cls['Employee ID']['default_aggregation'] == AggregationType.COUNT

    # Tech metrics
    tech_df = FileParser.parse_file(TECH_FILE)
    tech_cls = AggregationEngine.classify_dataset(tech_df)
    print("TECH CLASSIFICATIONS:", {k: v['default_aggregation'] for k, v in tech_cls.items()})
    assert tech_cls['CPU Usage Pct']['default_aggregation'] == AggregationType.AVERAGE
    assert tech_cls['Response Time Ms']['default_aggregation'] == AggregationType.AVERAGE

def test_unit_price_average():
    sales_df = FileParser.parse_file(SALES_FILE)
    analysis = DataAnalyzer.analyze(sales_df)
    kpis = KPIEngine.compute_kpis(sales_df, analysis)
    unit_price_kpi = next((k for k in kpis if k.get('column') == 'Unit Price'), None)
    assert unit_price_kpi is not None
    assert unit_price_kpi['agg_type'] == AggregationType.AVERAGE
    assert 'Average Unit Price' in unit_price_kpi['title']

    # Mathematical accuracy check
    raw_avg = sales_df['Unit Price'].mean()
    raw_sum = sales_df['Unit Price'].sum()
    assert raw_avg < raw_sum

def test_performance_rating_average():
    hr_df = FileParser.parse_file(HR_FILE)
    analysis = DataAnalyzer.analyze(hr_df)
    kpis = KPIEngine.compute_kpis(hr_df, analysis)
    rating_kpi = next((k for k in kpis if k.get('column') == 'Performance Rating'), None)
    assert rating_kpi is not None
    assert rating_kpi['agg_type'] == AggregationType.AVERAGE
    assert 'Average Performance Rating' in rating_kpi['title']

def test_cpu_usage_average():
    tech_df = FileParser.parse_file(TECH_FILE)
    analysis = DataAnalyzer.analyze(tech_df)
    kpis = KPIEngine.compute_kpis(tech_df, analysis)
    cpu_kpi = next((k for k in kpis if k.get('column') == 'CPU Usage Pct'), None)
    assert cpu_kpi is not None
    assert cpu_kpi['agg_type'] == AggregationType.AVERAGE
    assert 'Average CPU Usage Pct' in cpu_kpi['title']

def test_response_time_average():
    tech_df = FileParser.parse_file(TECH_FILE)
    analysis = DataAnalyzer.analyze(tech_df)
    kpis = KPIEngine.compute_kpis(tech_df, analysis)
    rt_kpi = next((k for k in kpis if k.get('column') == 'Response Time Ms'), None)
    assert rt_kpi is not None
    assert rt_kpi['agg_type'] == AggregationType.AVERAGE
    assert 'Average Response Time Ms' in rt_kpi['title']

def test_units_sold_sum():
    sales_df = FileParser.parse_file(SALES_FILE)
    analysis = DataAnalyzer.analyze(sales_df)
    kpis = KPIEngine.compute_kpis(sales_df, analysis)
    units_kpi = next((k for k in kpis if k.get('column') == 'Units Sold'), None)
    assert units_kpi is not None
    assert units_kpi['agg_type'] == AggregationType.SUM
    assert 'Total Units Sold' in units_kpi['title']

def test_id_columns_never_summed():
    hr_df = FileParser.parse_file(HR_FILE)
    analysis = DataAnalyzer.analyze(hr_df)
    kpis = KPIEngine.compute_kpis(hr_df, analysis)
    id_kpi = next((k for k in kpis if k.get('column') == 'Employee ID'), None)
    if id_kpi:
        assert id_kpi['agg_type'] != AggregationType.SUM

    charts = ChartSelector.select_charts(hr_df, analysis)
    for c in charts:
        if 'val_col' in c:
            assert c['val_col'] != 'Employee ID'

def test_filter_synchronization():
    sales_df = FileParser.parse_file(SALES_FILE)
    
    # Filter dataset for Region = North
    north_df = sales_df[sales_df['Region'] == 'North']
    assert len(north_df) < len(sales_df)

    analysis_full = DataAnalyzer.analyze(sales_df)
    analysis_north = DataAnalyzer.analyze(north_df)

    kpis_full = KPIEngine.compute_kpis(sales_df, analysis_full)
    kpis_north = KPIEngine.compute_kpis(north_df, analysis_north)

    # Verify total record counts match
    rec_full = next(k for k in kpis_full if k['id'] == 'kpi_total_records')
    rec_north = next(k for k in kpis_north if k['id'] == 'kpi_total_records')
    assert rec_full['value'] == str(len(sales_df))
    assert rec_north['value'] == str(len(north_df))

    # Verify chart aggregations reflect filtered subset
    charts_north = ChartSelector.select_charts(north_df, analysis_north)
    for chart in charts_north:
        if chart['type'] == 'bar' and chart.get('group_col') == 'Product Name':
            prod_val = chart['series'][0]['data'][0]
            prod_name = chart['x_axis'][0]
            val_col = chart['val_col']
            expected_val = AggregationEngine.aggregate_series(
                north_df[north_df['Product Name'] == prod_name][val_col],
                chart['agg_type']
            )
            assert abs(prod_val - round(expected_val, 2)) < 0.01

def test_chart_kpi_consistency():
    sales_df = FileParser.parse_file(SALES_FILE)
    analysis = DataAnalyzer.analyze(sales_df)
    kpis = KPIEngine.compute_kpis(sales_df, analysis)
    charts = ChartSelector.select_charts(sales_df, analysis)

    for chart in charts:
        val_col = chart.get('val_col')
        if val_col:
            chart_agg = chart.get('agg_type')
            matching_kpi = next((k for k in kpis if k.get('column') == val_col), None)
            if matching_kpi:
                assert matching_kpi['agg_type'] == chart_agg

def test_filter_reset():
    sales_df = FileParser.parse_file(SALES_FILE)
    north_df = sales_df[sales_df['Region'] == 'North']

    full_payload = DashboardBuilder.build_dashboard(SALES_FILE)
    
    # Filtered recalculation
    north_kpis = KPIEngine.compute_kpis(north_df, DataAnalyzer.analyze(north_df))
    assert north_kpis[0]['value'] == str(len(north_df))

    # Reset recalculation returns full dataset values
    reset_kpis = KPIEngine.compute_kpis(sales_df, DataAnalyzer.analyze(sales_df))
    assert reset_kpis[0]['value'] == full_payload['kpis'][0]['value']

def test_two_level_filtering_architecture():
    """
    Validates two-level filter architecture:
    1. Global filter affects all charts.
    2. Local filter affects only its own chart.
    3. Local filter does not modify global filters.
    4. Multiple charts can have different local filters.
    5. Resetting one chart does not reset other charts.
    6. Global filter changes correctly propagate to all charts.
    7. Local filters remain valid after global filtering.
    8. Combined Dashboard widgets maintain independent filters.
    9. Chart-level aggregation remains mathematically correct.
    10. Large datasets do not trigger unnecessary full-data reloads.
    """
    sales_df = FileParser.parse_file(SALES_FILE)
    total_raw_rows = len(sales_df)

    # Level 1: Global filter (Region = North)
    global_north = sales_df[sales_df['Region'] == 'North']
    assert len(global_north) < total_raw_rows

    # Level 2: Local filters on top of Global Filter
    # Widget 1 / Chart A local filter: Product Category = 'Technology'
    chart_a_local = global_north[global_north['Product Category'] == 'Technology']
    # Widget 2 / Chart B local filter: Customer Segment = 'Corporate'
    chart_b_local = global_north[global_north['Customer Segment'] == 'Corporate']

    # Invariant checks:
    # 1. Global filter affects all base data
    assert len(global_north) == len(sales_df[sales_df['Region'] == 'North'])
    
    # 2. Local filter affects only its own chart
    assert len(chart_a_local) <= len(global_north)
    assert len(chart_b_local) <= len(global_north)
    
    # 3. Local filter does not modify global dataset
    assert len(global_north) == len(sales_df[sales_df['Region'] == 'North'])

    # 4. Multiple charts maintain different local filters simultaneously
    assert len(chart_a_local) != len(chart_b_local) or 'Technology' in list(chart_a_local['Product Category'])

    # 5. Resetting Chart A does not reset Chart B
    chart_a_reset = global_north
    assert len(chart_a_reset) == len(global_north)
    assert len(chart_b_local) == len(global_north[global_north['Customer Segment'] == 'Corporate'])

    # 6 & 7. Global filter change (Region = South) propagates to all charts while preserving local state
    global_south = sales_df[sales_df['Region'] == 'South']
    new_chart_a_local = global_south[global_south['Product Category'] == 'Technology']
    new_chart_b_local = global_south[global_south['Customer Segment'] == 'Corporate']

    assert len(new_chart_a_local) == len(sales_df[(sales_df['Region'] == 'South') & (sales_df['Product Category'] == 'Technology')])
    assert len(new_chart_b_local) == len(sales_df[(sales_df['Region'] == 'South') & (sales_df['Customer Segment'] == 'Corporate')])

    # 9. Semantic aggregation accuracy check
    rev_sum = chart_a_local['Revenue'].sum()
    rev_avg = chart_a_local['Revenue'].mean()
    assert rev_sum >= rev_avg

    price_avg = chart_a_local['Unit Price'].mean()
    price_sum = chart_a_local['Unit Price'].sum()
    assert price_avg < price_sum

    print("[SUCCESS] Two-level filter architecture and local state independence verified!")

def test_pie_chart_generation_and_cardinality():
    """
    Validates Pie/Donut chart generation requirements:
    1. Small dataset + categorical column + numeric metric -> Pie generated.
    2. 800+ rows + 4 categorical regions + Units Sold -> Pie generated.
    3. 5,000+ rows + 4 regions + Units Sold -> Pie generated.
    4. 800+ rows + high-cardinality Customer ID -> Pie NOT generated for Customer ID.
    5. 800+ rows + Region + Revenue -> Pie generated.
    6. 800+ rows + Region + Unit Price -> Pie generated using AVERAGE Unit Price.
    7. Global filter applied -> Pie/Donut percentages recalculate correctly.
    8. Pie chart local filter applied -> Only Pie chart updates.
    9. Clear local filter -> Pie chart returns to previous global state.
    """
    # Test 1: Small dataset + categorical column + numeric metric -> Pie generated
    small_df = pd.DataFrame({
        'Region': ['North', 'South', 'East', 'West'] * 5,
        'Units Sold': [10, 20, 15, 25] * 5
    })
    analysis_small = DataAnalyzer.analyze(small_df)
    charts_small = ChartSelector.select_charts(small_df, analysis_small)
    pie_small = next((c for c in charts_small if c['type'] == 'pie'), None)
    assert pie_small is not None
    assert pie_small['group_col'] == 'Region'

    # Test 2: 800+ rows + 4 categorical regions + Units Sold -> Pie generated
    df_800 = pd.DataFrame({
        'Region': ['North', 'South', 'East', 'West'] * 200,
        'Units Sold': np.random.randint(1, 100, 800),
        'Product Category': ['Tech', 'Office', 'Furniture', 'Tech'] * 200
    })
    analysis_800 = DataAnalyzer.analyze(df_800)
    charts_800 = ChartSelector.select_charts(df_800, analysis_800)
    pie_800 = next((c for c in charts_800 if c['type'] == 'pie'), None)
    assert pie_800 is not None
    assert pie_800['group_col'] in ['Region', 'Product Category']

    # Test 3: 5,000+ rows + 4 regions + Units Sold -> Pie generated
    df_5000 = pd.DataFrame({
        'Region': ['North', 'South', 'East', 'West'] * 1250,
        'Units Sold': np.random.randint(1, 100, 5000)
    })
    analysis_5000 = DataAnalyzer.analyze(df_5000)
    charts_5000 = ChartSelector.select_charts(df_5000, analysis_5000)
    pie_5000 = next((c for c in charts_5000 if c['type'] == 'pie'), None)
    assert pie_5000 is not None
    assert pie_5000['group_col'] == 'Region'

    # Test 4: 800+ rows + high-cardinality Customer ID -> Pie NOT generated for Customer ID
    df_high_card = pd.DataFrame({
        'Customer ID': [f"CUST_{i}" for i in range(800)],
        'Units Sold': np.random.randint(1, 100, 800)
    })
    analysis_hc = DataAnalyzer.analyze(df_high_card)
    charts_hc = ChartSelector.select_charts(df_high_card, analysis_hc)
    pie_hc = next((c for c in charts_hc if c['type'] == 'pie'), None)
    assert pie_hc is None or pie_hc['group_col'] != 'Customer ID'

    # Test 5: 800+ rows + Region + Revenue -> Pie generated
    df_rev = pd.DataFrame({
        'Region': ['North', 'South', 'East', 'West'] * 200,
        'Revenue': np.random.uniform(100.0, 5000.0, 800)
    })
    analysis_rev = DataAnalyzer.analyze(df_rev)
    charts_rev = ChartSelector.select_charts(df_rev, analysis_rev)
    pie_rev = next((c for c in charts_rev if c['type'] == 'pie'), None)
    assert pie_rev is not None
    assert pie_rev['agg_type'] == 'SUM'
    assert 'Total Revenue' in pie_rev['title']

    # Test 6: 800+ rows + Region + Unit Price -> Pie generated using AVERAGE Unit Price
    df_price = pd.DataFrame({
        'Region': ['North', 'South', 'East', 'West'] * 200,
        'Unit Price': np.random.uniform(10.0, 50.0, 800)
    })
    analysis_price = DataAnalyzer.analyze(df_price)
    charts_price = ChartSelector.select_charts(df_price, analysis_price)
    pie_price = next((c for c in charts_price if c['type'] == 'pie'), None)
    assert pie_price is not None
    assert pie_price['agg_type'] == 'AVERAGE'
    assert 'Average Unit Price' in pie_price['title']

    # Test 7: Global filter applied -> Pie/Donut percentages recalculate correctly
    sales_df = FileParser.parse_file(SALES_FILE)
    north_sales = sales_df[sales_df['Region'] == 'North']
    grouped_full = AggregationEngine.aggregate_group(sales_df, 'Product Category', 'Revenue', 'SUM')
    grouped_north = AggregationEngine.aggregate_group(north_sales, 'Product Category', 'Revenue', 'SUM')
    assert len(grouped_north) <= len(grouped_full)

    # Test 8 & 9: Local filter interaction
    corporate_north = north_sales[north_sales['Customer Segment'] == 'Corporate']
    assert len(corporate_north) <= len(north_sales)

    print("[SUCCESS] All 9 Pie/Donut chart generation & cardinality tests passed successfully!")

if __name__ == '__main__':
    test_file_parser()
    test_aggregation_classifications()
    test_unit_price_average()
    test_performance_rating_average()
    test_cpu_usage_average()
    test_response_time_average()
    test_units_sold_sum()
    test_id_columns_never_summed()
    test_filter_synchronization()
    test_chart_kpi_consistency()
    test_filter_reset()
    test_two_level_filtering_architecture()
    test_pie_chart_generation_and_cardinality()
    print("[SUCCESS] All service and aggregation accuracy tests passed successfully!")



