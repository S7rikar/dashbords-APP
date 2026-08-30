/**
 * Main App Controller & State Management
 */

const AppStore = {
  activePayload: null,
  dataTableInstance: null,
  globalFilteredRecords: [],
  chartFilterStates: {},

  init() {
    UploadEngine.init();
    this.attachGlobalEvents();
    
    // Load default RP Emp Reference sample on start
    this.loadSample('rp');
  },

  attachGlobalEvents() {
    // Theme toggle
    $('#btn-theme-toggle').on('click', () => {
      const currentTheme = document.documentElement.getAttribute('data-theme');
      const newTheme = currentTheme === 'light' ? 'dark' : 'light';
      document.documentElement.setAttribute('data-theme', newTheme);
      
      const icon = $('#btn-theme-toggle i');
      icon.toggleClass('fa-moon fa-sun');

      // Re-render ECharts with new theme options
      if (this.activePayload && this.activePayload.charts) {
        const updatedCharts = this.recalculateCharts(this.globalFilteredRecords);
        ChartsEngine.renderCharts(updatedCharts);
      }
    });

    // Live refresh
    $('#btn-refresh').on('click', () => {
      $.get('/api/refresh', (data) => {
        this.loadDashboardData(data);
      });
    });

    // Export PDF
    $('#btn-export-pdf').on('click', () => {
      ExportEngine.exportToPDF();
    });

    // Export CSV
    $('#btn-export-csv').on('click', () => {
      ExportEngine.downloadCSV();
    });

    // Sample chips
    $('.sample-chip').off('click').on('click', function() {
      $('.sample-chip').removeClass('active');
      $(this).addClass('active');
      const sampleId = $(this).data('sample');
      AppStore.loadSample(sampleId);
    });
  },

  loadSample(sampleId) {
    $.get(`/api/sample-data/${sampleId}`, (data) => {
      this.loadDashboardData(data);
    });
  },

  loadDashboardData(payload) {
    if (!payload || payload.status !== 'success') return;
    this.activePayload = payload;
    this.globalFilteredRecords = payload.table ? payload.table.records : [];
    this.chartFilterStates = {};

    // 1. Update File Header Info
    $('#active-filename').text(payload.file_name);
    if (payload.is_db_dashboard) {
      $('#file-row-col-meta').text(`(${payload.summary_kpis.headcount} employees, ${payload.summary_kpis.total_records} record-months)`);
    } else if (payload.summary) {
      $('#file-row-col-meta').text(`(${payload.summary.total_rows} rows, ${payload.summary.total_cols} cols)`);
    }

    // 2. Populate Sheet Selector Dropdown
    const sheetSelect = $('#sheet-select');
    sheetSelect.empty();
    if (payload.available_sheets && payload.available_sheets.length > 0) {
      payload.available_sheets.forEach(sheet => {
        sheetSelect.append(`<option value="${sheet}" ${sheet === payload.selected_sheet ? 'selected' : ''}>${sheet}</option>`);
      });

      if (payload.available_sheets.length > 1) {
        $('#sheet-selector-container').show();
      } else {
        $('#sheet-selector-container').hide();
      }
    } else {
      $('#sheet-selector-container').hide();
    }


    // 3. Check if DB dataset or Generic dataset
    if (payload.is_db_dashboard) {
      $('#generic-filter-card').hide();
      $('#db-panel-container').show();
      this.renderDBControls(payload);
    } else {
      $('#db-panel-container').hide();
      $('#generic-filter-card').show();
      // Render Generic Filters
      FiltersEngine.renderFilters(payload.filters);
    }

    // 4. Render KPIs
    this.renderKPIs(payload.kpis);

    // 5. Render Charts
    const initialCharts = this.recalculateCharts(this.globalFilteredRecords);
    ChartsEngine.renderCharts(initialCharts);

    // 6. Render Data Table
    this.renderDataTable(payload.table);
  },

  renderDBControls(payload) {
    if (!payload.filters || !payload.targets) return;

    const filters = payload.filters;
    const targets = payload.targets;

    // Handle DB_REF_ONLY mode notice banner and disabled controls
    const noticeBanner = $('#db-notice-banner');
    if (payload.is_ref_only && payload.notice_banner) {
      noticeBanner.show();
      $('#db-notice-title').text(payload.notice_banner.title);
      $('#db-notice-message').text(payload.notice_banner.message);

      // Disable Productivity target inputs & Weight slider
      $('.db-prod-card').addClass('db-group-disabled');
      $('.db-weight-card').addClass('db-group-disabled');
      $('.db-prod-input').prop('disabled', true);
      $('#db-weight-slider').prop('disabled', true);
    } else {
      noticeBanner.hide();
      $('.db-prod-card').removeClass('db-group-disabled');
      $('.db-weight-card').removeClass('db-group-disabled');
      $('.db-prod-input').prop('disabled', false);
      $('#db-weight-slider').prop('disabled', false);
    }

    // 1. Render LOB chips
    const lobBox = $('#db-lob-chips');
    lobBox.empty();
    filters.lobs.all.forEach(lob => {
      const isActive = filters.lobs.selected.includes(lob);
      lobBox.append(`<span class="db-chip ${isActive ? 'active' : ''}" data-lob="${lob}">${lob}</span>`);
    });

    // 2. Render Site chips
    const siteBox = $('#db-site-chips');
    siteBox.empty();
    filters.sites.all.forEach(site => {
      const isActive = filters.sites.selected.includes(site);
      siteBox.append(`<span class="db-chip ${isActive ? 'active' : ''}" data-site="${site}">${site}</span>`);
    });

    // 3. Render Tenure chips
    const tenureBox = $('#db-tenure-chips');
    tenureBox.empty();
    filters.tenures.all.forEach(tenure => {
      const isActive = filters.tenures.selected.includes(tenure);
      tenureBox.append(`<span class="db-chip ${isActive ? 'active' : ''}" data-tenure="${tenure}">${tenure}</span>`);
    });

    // 4. Populate Productivity Target Inputs
    const pt = targets.productivity;
    if (!payload.is_ref_only) {
      $('#db-prod-b2').val(pt.band_2_min);
      $('#db-prod-b3').val(pt.band_3_min);
      $('#db-prod-b4').val(pt.band_4_min);
      $('#db-prod-b5').val(pt.band_5_min);
    } else {
      $('#db-prod-b2, #db-prod-b3, #db-prod-b4, #db-prod-b5').val('N/A');
    }

    // 5. Populate QA Target Inputs
    const qt = targets.qa;
    $('#db-qa-b2').val(qt.band_2_min);
    $('#db-qa-b3').val(qt.band_3_min);
    $('#db-qa-b4').val(qt.band_4_min);
    $('#db-qa-b5').val(qt.band_5_min);

    // 6. Weight Slider
    const prodWeight = payload.weights ? payload.weights.productivity_pct : 65;
    const qaWeight = 100 - prodWeight;
    $('#db-weight-slider').val(prodWeight);
    if (!payload.is_ref_only) {
      $('#db-weight-label').text(`${Math.round(prodWeight)}% Prod / ${Math.round(qaWeight)}% QA`);
    } else {
      $('#db-weight-label').text('100% QA (Ref Only)');
    }

    // Attach DB event listeners
    this.attachDBListeners();
  },


  attachDBListeners() {
    // Chip toggle listeners
    $('.db-chip').off('click').on('click', function() {
      $(this).toggleClass('active');
      AppStore.triggerDBRecalculate();
    });

    // Target input change listeners
    $('.db-target-input').off('change').on('change', () => {
      AppStore.triggerDBRecalculate();
    });

    // Weight slider listener
    $('#db-weight-slider').off('input change').on('input change', function() {
      const pw = parseFloat($(this).val());
      const qw = 100 - pw;
      $('#db-weight-label').text(`${Math.round(pw)}% Prod / ${Math.round(qw)}% QA`);
      AppStore.triggerDBRecalculate();
    });

    // Reset button
    $('#btn-db-reset').off('click').on('click', () => {
      $('.db-chip').addClass('active');
      AppStore.triggerDBRecalculate(true);
    });
  },

  triggerDBRecalculate(isReset = false) {
    if (!this.activePayload || !this.activePayload.is_db_dashboard) return;

    // Collect selected LOBs
    const selectedLobs = [];
    $('#db-lob-chips .db-chip.active').each(function() {
      selectedLobs.push($(this).data('lob'));
    });

    // Collect selected Sites
    const selectedSites = [];
    $('#db-site-chips .db-chip.active').each(function() {
      selectedSites.push($(this).data('site'));
    });

    // Collect selected Tenures
    const selectedTenures = [];
    $('#db-tenure-chips .db-chip.active').each(function() {
      selectedTenures.push($(this).data('tenure'));
    });

    // Productivity target overrides (if reset is false)
    let prodOverrides = null;
    if (!isReset) {
      prodOverrides = {
        band_2_min: parseFloat($('#db-prod-b2').val()),
        band_3_min: parseFloat($('#db-prod-b3').val()),
        band_4_min: parseFloat($('#db-prod-b4').val()),
        band_5_min: parseFloat($('#db-prod-b5').val())
      };
    }

    // QA target overrides
    let qaOverrides = null;
    if (!isReset) {
      qaOverrides = {
        band_2_min: parseFloat($('#db-qa-b2').val()),
        band_3_min: parseFloat($('#db-qa-b3').val()),
        band_4_min: parseFloat($('#db-qa-b4').val()),
        band_5_min: parseFloat($('#db-qa-b5').val())
      };
    }

    const prodWeight = isReset ? 65.0 : parseFloat($('#db-weight-slider').val());
    const qaWeight = 100.0 - prodWeight;

    const requestPayload = {
      selected_lobs: selectedLobs,
      selected_sites: selectedSites,
      selected_tenures: selectedTenures,
      prod_target_overrides: prodOverrides,
      qa_target_overrides: qaOverrides,
      prod_weight: prodWeight,
      qa_weight: qaWeight
    };

    $.ajax({
      url: '/api/db/recalculate',
      type: 'POST',
      contentType: 'application/json',
      data: JSON.stringify(requestPayload),
      success: (payload) => {
        if (payload.status === 'success') {
          this.activePayload = payload;
          this.globalFilteredRecords = payload.table ? payload.table.records : [];
          
          // Update KPIs, Charts, Table
          this.renderKPIs(payload.kpis);
          
          // Update target input values with newly resolved targets if reset or changed
          const pt = payload.targets.productivity;
          $('#db-prod-b2').val(pt.band_2_min);
          $('#db-prod-b3').val(pt.band_3_min);
          $('#db-prod-b4').val(pt.band_4_min);
          $('#db-prod-b5').val(pt.band_5_min);

          const qt = payload.targets.qa;
          $('#db-qa-b2').val(qt.band_2_min);
          $('#db-qa-b3').val(qt.band_3_min);
          $('#db-qa-b4').val(qt.band_4_min);
          $('#db-qa-b5').val(qt.band_5_min);

          ChartsEngine.renderCharts(payload.charts);
          this.renderDataTable(payload.table);
        }
      }
    });
  },

  onFiltersApplied(filteredRecords) {

    if (!this.activePayload) return;
    this.globalFilteredRecords = filteredRecords;

    const totalRows = this.activePayload.summary.total_rows;
    const totalCols = this.activePayload.summary.total_cols;
    
    // 1. Update header count
    if (filteredRecords.length === totalRows) {
      $('#file-row-col-meta').text(`(${totalRows} rows, ${totalCols} cols)`);
    } else {
      $('#file-row-col-meta').text(`(${filteredRecords.length} of ${totalRows} rows, ${totalCols} cols)`);
    }

    // 2. Recalculate KPIs
    const updatedKPIs = this.recalculateKPIs(filteredRecords);
    this.renderKPIs(updatedKPIs);

    // 3. Recalculate Charts with their respective local filters applied to globalFilteredRecords
    const updatedCharts = this.recalculateCharts(filteredRecords);
    ChartsEngine.renderCharts(updatedCharts);

    // 4. Update DataTables
    if (this.dataTableInstance) {
      this.dataTableInstance.clear();
      this.dataTableInstance.rows.add(filteredRecords);
      this.dataTableInstance.draw();
    }
  },

  getChartFilterState(chartId, chartConfig) {
    if (!this.chartFilterStates[chartId]) {
      this.chartFilterStates[chartId] = {
        group_col: chartConfig.group_col || chartConfig.cat_col || '',
        val_col: chartConfig.val_col || '',
        val1_col: chartConfig.val1_col || '',
        val2_col: chartConfig.val2_col || '',
        agg_type: chartConfig.agg_type || '',
        agg1_type: chartConfig.agg1_type || '',
        agg2_type: chartConfig.agg2_type || '',
        local_filters: {}
      };
    }
    return this.chartFilterStates[chartId];
  },

  updateChartLocalState(chartId, newPartialState) {
    if (!this.activePayload || !this.activePayload.charts) return;
    const chartConfig = this.activePayload.charts.find(c => c.id === chartId);
    if (!chartConfig) return;

    const state = this.getChartFilterState(chartId, chartConfig);
    Object.assign(state, newPartialState);

    // Auto-align agg_type with semantic default classification if val_col changed without explicit agg_type
    if (newPartialState.val_col && !newPartialState.agg_type && this.activePayload.classifications) {
      const meta = this.activePayload.classifications[newPartialState.val_col];
      if (meta && meta.default_aggregation) {
        state.agg_type = meta.default_aggregation;
      }
    }

    this.updateSingleChart(chartId);
  },

  resetChartLocalState(chartId) {
    delete this.chartFilterStates[chartId];
    ChartsEngine.renderControlsForChart(chartId);
    this.updateSingleChart(chartId);
  },

  updateSingleChart(chartId) {
    if (!this.activePayload || !this.activePayload.charts) return;
    const chartConfig = this.activePayload.charts.find(c => c.id === chartId);
    if (!chartConfig) return;

    const updatedChart = this.recalculateSingleChart(chartConfig, this.globalFilteredRecords);
    ChartsEngine.updateSingleChart(updatedChart);
  },

  recalculateSingleChart(chart, records) {
    if (this.activePayload && this.activePayload.is_db_dashboard) {
      return JSON.parse(JSON.stringify(chart));
    }

    const updatedChart = JSON.parse(JSON.stringify(chart));
    const state = this.getChartFilterState(chart.id, chart);
    const classifications = (this.activePayload && this.activePayload.classifications) ? this.activePayload.classifications : {};


    // 1. Apply Local Chart Filters on top of Global Records
    let chartRecords = records;
    const localFilters = state.local_filters || {};
    const activeLocalCols = Object.keys(localFilters).filter(k => localFilters[k] !== '' && localFilters[k] !== null && localFilters[k] !== undefined);
    
    if (activeLocalCols.length > 0) {
      chartRecords = records.filter(row => {
        for (const col of activeLocalCols) {
          if (String(row[col]) !== String(localFilters[col])) return false;
        }
        return true;
      });
    }

    // 2. Extract dimension, metric, and aggregation selections
    const groupCol = state.group_col || chart.group_col || chart.cat_col;
    const valCol = state.val_col || chart.val_col;
    const val1Col = state.val1_col || chart.val1_col;
    const val2Col = state.val2_col || chart.val2_col;

    const defaultAgg = (valCol && classifications[valCol]) ? classifications[valCol].default_aggregation : 'SUM';
    const aggType = state.agg_type || chart.agg_type || defaultAgg;
    const agg1 = state.agg1_type || chart.agg1_type || ((val1Col && classifications[val1Col]) ? classifications[val1Col].default_aggregation : 'SUM');
    const agg2 = state.agg2_type || chart.agg2_type || ((val2Col && classifications[val2Col]) ? classifications[val2Col].default_aggregation : 'AVERAGE');

    updatedChart.group_col = groupCol;
    updatedChart.val_col = valCol;
    updatedChart.val1_col = val1Col;
    updatedChart.val2_col = val2Col;
    updatedChart.agg_type = aggType;

    // Build subtitle filter indicator
    let filterIndicator = activeLocalCols.length > 0
      ? activeLocalCols.map(c => `${c}: ${localFilters[c]}`).join(' | ')
      : '';
    if (filterIndicator) {
      updatedChart.subtitle = (chart.subtitle ? chart.subtitle + ' • ' : '') + `[Local Filter: ${filterIndicator}]`;
    }

    // 3. Recalculate Visualizations
    if (chart.type === 'line' && groupCol && valCol) {
      const groupedMap = {};
      chartRecords.forEach(r => {
        const dateVal = r[groupCol] ? String(r[groupCol]).substring(0, 10) : 'Unknown';
        const numVal = parseFloat(r[valCol]);
        if (!isNaN(numVal)) {
          if (!groupedMap[dateVal]) groupedMap[dateVal] = [];
          groupedMap[dateVal].push(numVal);
        }
      });

      const sortedDates = Object.keys(groupedMap).sort();
      const yVals = sortedDates.map(d => {
        const arr = groupedMap[d];
        const sum = arr.reduce((a, b) => a + b, 0);
        const val = aggType === 'AVERAGE' ? sum / arr.length : (aggType === 'COUNT' ? arr.length : sum);
        return Math.round(val * 100) / 100;
      });

      updatedChart.x_axis = sortedDates;
      if (updatedChart.series && updatedChart.series[0]) {
        updatedChart.series[0].name = `${aggType === 'AVERAGE' ? 'Avg' : (aggType === 'COUNT' ? 'Count' : 'Total')} ${valCol}`;
        updatedChart.series[0].data = yVals;
      }
    } else if (chart.type === 'bar' && groupCol && valCol) {
      const groupedMap = {};
      chartRecords.forEach(r => {
        const catVal = r[groupCol] !== null && r[groupCol] !== undefined ? String(r[groupCol]) : 'Unknown';
        const numVal = parseFloat(r[valCol]);
        if (!isNaN(numVal)) {
          if (!groupedMap[catVal]) groupedMap[catVal] = [];
          groupedMap[catVal].push(numVal);
        }
      });

      const catEntries = Object.keys(groupedMap).map(cat => {
        const arr = groupedMap[cat];
        const sum = arr.reduce((a, b) => a + b, 0);
        const val = aggType === 'AVERAGE' ? sum / arr.length : (aggType === 'COUNT' ? arr.length : sum);
        return { cat, val };
      });

      catEntries.sort((a, b) => b.val - a.val);
      const top12 = catEntries.slice(0, 12);

      updatedChart.x_axis = top12.map(e => e.cat);
      if (updatedChart.series && updatedChart.series[0]) {
        updatedChart.series[0].name = `${aggType === 'AVERAGE' ? 'Avg' : (aggType === 'COUNT' ? 'Count' : 'Total')} ${valCol}`;
        updatedChart.series[0].data = top12.map(e => Math.round(e.val * 100) / 100);
      }
    } else if (chart.type === 'pie' && groupCol && valCol) {
      const groupedMap = {};
      chartRecords.forEach(r => {
        const catVal = r[groupCol] !== null && r[groupCol] !== undefined ? String(r[groupCol]) : 'Unknown';
        const numVal = parseFloat(r[valCol]);
        if (!isNaN(numVal)) {
          if (!groupedMap[catVal]) groupedMap[catVal] = [];
          groupedMap[catVal].push(numVal);
        }
      });

      const catEntries = Object.keys(groupedMap).map(cat => {
        const arr = groupedMap[cat];
        const sum = arr.reduce((a, b) => a + b, 0);
        const val = aggType === 'AVERAGE' ? sum / arr.length : (aggType === 'COUNT' ? arr.length : sum);
        return { name: cat, value: Math.round(val * 100) / 100 };
      });

      catEntries.sort((a, b) => b.value - a.value);

      if (catEntries.length > 10) {
        const topPart = catEntries.slice(0, 9);
        const otherPart = catEntries.slice(9);
        const otherVal = otherPart.reduce((acc, item) => acc + item.value, 0);
        updatedChart.series_data = topPart.concat([{ name: 'Other', value: Math.round(otherVal * 100) / 100 }]);
      } else {
        updatedChart.series_data = catEntries;
      }

      const aggPrefix = aggType === 'AVERAGE' ? 'Average' : (aggType === 'COUNT' ? 'Count of' : 'Total');
      updatedChart.title = `${aggPrefix} ${valCol} Distribution by ${groupCol}`;
    } else if (chart.type === 'multi_bar' && groupCol && val1Col && val2Col) {
      const map1 = {};
      const map2 = {};
      chartRecords.forEach(r => {
        const catVal = r[groupCol] !== null && r[groupCol] !== undefined ? String(r[groupCol]) : 'Unknown';
        const n1 = parseFloat(r[val1Col]);
        const n2 = parseFloat(r[val2Col]);
        if (!isNaN(n1)) {
          if (!map1[catVal]) map1[catVal] = [];
          map1[catVal].push(n1);
        }
        if (!isNaN(n2)) {
          if (!map2[catVal]) map2[catVal] = [];
          map2[catVal].push(n2);
        }
      });

      const categories = Array.from(new Set([...Object.keys(map1), ...Object.keys(map2)])).slice(0, 10);
      const data1 = categories.map(cat => {
        const arr = map1[cat] || [];
        if (arr.length === 0) return 0;
        const sum = arr.reduce((a, b) => a + b, 0);
        return Math.round((agg1 === 'AVERAGE' ? sum / arr.length : (agg1 === 'COUNT' ? arr.length : sum)) * 100) / 100;
      });

      const data2 = categories.map(cat => {
        const arr = map2[cat] || [];
        if (arr.length === 0) return 0;
        const sum = arr.reduce((a, b) => a + b, 0);
        return Math.round((agg2 === 'AVERAGE' ? sum / arr.length : (agg2 === 'COUNT' ? arr.length : sum)) * 100) / 100;
      });

      updatedChart.x_axis = categories;
      if (updatedChart.series && updatedChart.series.length >= 2) {
        updatedChart.series[0].name = val1Col;
        updatedChart.series[0].data = data1;
        updatedChart.series[1].name = val2Col;
        updatedChart.series[1].data = data2;
      }
    } else if (chart.type === 'scatter' && val1Col && val2Col) {
      const scatterData = [];
      chartRecords.slice(0, 100).forEach(r => {
        const n1 = parseFloat(r[val1Col]);
        const n2 = parseFloat(r[val2Col]);
        if (!isNaN(n1) && !isNaN(n2)) {
          scatterData.push([Math.round(n1 * 100) / 100, Math.round(n2 * 100) / 100]);
        }
      });

      updatedChart.x_axis_name = val1Col;
      updatedChart.y_axis_name = val2Col;
      updatedChart.series_data = scatterData;
    }

    return updatedChart;
  },

  recalculateCharts(filteredRecords) {
    if (!this.activePayload || !this.activePayload.charts) return [];

    return this.activePayload.charts.map(chart => {
      return this.recalculateSingleChart(chart, filteredRecords);
    });
  },

  formatValue(val, classification) {
    if (val === null || val === undefined || isNaN(val)) return '0';
    const prefix = classification ? (classification.unit_prefix || '') : '';
    const suffix = classification ? (classification.unit_suffix || '') : '';
    const absVal = Math.abs(val);

    let numStr = '';
    if (absVal >= 1000000) {
      numStr = (val / 1000000).toFixed(2) + 'M';
    } else if (absVal >= 1000) {
      numStr = (val / 1000).toFixed(1) + 'K';
    } else if (Number.isInteger(val)) {
      numStr = val.toLocaleString();
    } else {
      numStr = val.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    return prefix + numStr + suffix;
  },

  renderKPIs(kpis) {
    const container = $('#kpi-cards-container');
    container.empty();

    if (!kpis || kpis.length === 0) return;

    kpis.forEach(kpi => {
      const card = `
        <div class="kpi-card color-${kpi.color || 'primary'}">
          <div class="kpi-top">
            <div class="kpi-title">${kpi.title}</div>
            <div class="kpi-icon"><i class="fa-solid ${kpi.icon || 'fa-chart-simple'}"></i></div>
          </div>
          <div class="kpi-value">${kpi.value}</div>
          <div class="kpi-subtitle">${kpi.subtitle || ''}</div>
        </div>
      `;
      container.append(card);
    });
  },

  renderDataTable(tableData) {
    if (!tableData) return;

    if (this.dataTableInstance) {
      this.dataTableInstance.destroy();
      $('#main-data-table').empty();
    }

    const headerRow = $('#table-header-row');
    const bodyRows = $('#table-body-rows');

    // Build header columns
    const columns = tableData.columns;
    let headerHtml = '';
    columns.forEach(col => {
      headerHtml += `<th>${col.title}</th>`;
    });
    $('#main-data-table').html(`<thead><tr>${headerHtml}</tr></thead><tbody></tbody>`);

    // Format DataTables columns parameter
    const dtColumns = columns.map(col => ({
      data: col.data,
      title: col.title,
      defaultContent: ''
    }));

    // Initialize DataTable
    this.dataTableInstance = $('#main-data-table').DataTable({
      data: tableData.records,
      columns: dtColumns,
      pageLength: 10,
      lengthMenu: [10, 25, 50, 100],
      responsive: true,
      order: [],
      language: {
        search: "_INPUT_",
        searchPlaceholder: "Search records..."
      }
    });
  }
};

$(document).ready(() => {
  AppStore.init();
});
