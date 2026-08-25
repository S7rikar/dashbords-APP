/**
 * Charts Engine - Manages Apache ECharts instances
 */

const ChartsEngine = {
  instances: {},

  // Vibrant, modern ECharts color palettes matching dark/light themes
  colorPalette: [
    '#6366f1', '#a855f7', '#06b6d4', '#10b981', 
    '#f59e0b', '#ec4899', '#3b82f6', '#8b5cf6'
  ],

  getThemeColors() {
    const isDark = document.documentElement.getAttribute('data-theme') !== 'light';
    return {
      text: isDark ? '#94a3b8' : '#475569',
      splitLine: isDark ? 'rgba(255, 255, 255, 0.06)' : 'rgba(0, 0, 0, 0.06)',
      tooltipBg: isDark ? 'rgba(18, 24, 38, 0.9)' : 'rgba(255, 255, 255, 0.95)',
      tooltipBorder: isDark ? 'rgba(255, 255, 255, 0.1)' : 'rgba(0, 0, 0, 0.1)',
      tooltipText: isDark ? '#f8fafc' : '#0f172a'
    };
  },

  destroyAll() {
    Object.keys(this.instances).forEach(id => {
      if (this.instances[id]) {
        this.instances[id].dispose();
      }
    });
    this.instances = {};
  },

  renderCharts(chartsData, containerId = 'charts-grid-container') {
    this.destroyAll();
    const container = document.getElementById(containerId);
    if (!container) return;
    
    container.innerHTML = '';

    if (!chartsData || chartsData.length === 0) {
      container.innerHTML = `<div style="grid-column: 1/-1; text-align: center; color: var(--text-muted); padding: 3rem;">No charts available for this dataset.</div>`;
      return;
    }

    chartsData.forEach((chartConfig, idx) => {
      const cardEl = document.createElement('div');
      cardEl.className = `chart-card ${chartConfig.type === 'line' || chartConfig.type === 'multi_bar' ? 'full-width' : ''}`;
      cardEl.id = `card_${chartConfig.id}`;

      cardEl.innerHTML = `
        <div class="chart-header">
          <div class="chart-title-area">
            <h3 id="title_${chartConfig.id}">${chartConfig.title}</h3>
            <div class="chart-subtitle" id="subtitle_${chartConfig.id}">${chartConfig.subtitle || ''}</div>
          </div>
          <div style="display: flex; align-items: center; gap: 0.5rem;">
            <span class="chart-ai-badge" title="${chartConfig.recommendation_reason || ''}">
              <i class="fa-solid fa-wand-magic-sparkles"></i> AI Choice
            </span>
            <div class="chart-actions">
              <button class="chart-btn btn-toggle-controls" id="btn_ctrl_${chartConfig.id}" onclick="ChartsEngine.toggleControls('${chartConfig.id}')" title="Chart-Level Controls">
                <i class="fa-solid fa-sliders"></i>
              </button>
              <button class="chart-btn" onclick="ChartsEngine.downloadChart('${chartConfig.id}')" title="Download PNG">
                <i class="fa-solid fa-download"></i>
              </button>
            </div>
          </div>
        </div>
        <div class="chart-controls-panel" id="controls_${chartConfig.id}" style="display: none;"></div>
        <div class="chart-container" id="${chartConfig.id}"></div>
      `;

      container.appendChild(cardEl);

      // Render controls for this chart
      this.renderControlsForChart(chartConfig.id);

      // Initialize ECharts instance
      setTimeout(() => {
        const dom = document.getElementById(chartConfig.id);
        if (dom) {
          const chart = echarts.init(dom);
          this.instances[chartConfig.id] = chart;
          this.setChartOptions(chart, chartConfig);
        }
      }, 50);
    });

    window.removeEventListener('resize', this.handleResize);
    window.addEventListener('resize', this.handleResize);
  },

  toggleControls(chartId) {
    const panel = $(`#controls_${chartId}`);
    const btn = $(`#btn_ctrl_${chartId}`);
    panel.slideToggle(180);
    btn.toggleClass('chart-btn-active');
  },

  renderControlsForChart(chartId) {
    if (!AppStore.activePayload || !AppStore.activePayload.charts) return;
    const chartConfig = AppStore.activePayload.charts.find(c => c.id === chartId);
    if (!chartConfig) return;

    const panel = $(`#controls_${chartId}`);
    if (!panel.length) return;

    const classifications = AppStore.activePayload.classifications || {};
    const state = AppStore.getChartFilterState(chartId, chartConfig);
    const records = AppStore.globalFilteredRecords || [];

    const numCols = Object.keys(classifications).filter(c => classifications[c].is_numeric);
    const catCols = Object.keys(classifications).filter(c => classifications[c].is_categorical || classifications[c].is_datetime);

    let html = '<div class="chart-controls-grid">';

    // 1. Dimension / Category Selector
    if (chartConfig.type === 'line' || chartConfig.type === 'bar' || chartConfig.type === 'pie' || chartConfig.type === 'multi_bar') {
      const curGroup = state.group_col || chartConfig.group_col || chartConfig.cat_col;
      const groupOptions = catCols.map(c => `<option value="${c}" ${c === curGroup ? 'selected' : ''}>${c}</option>`).join('');
      html += `
        <div class="chart-control-item">
          <label><i class="fa-solid fa-layer-group"></i> Category / Dimension</label>
          <select class="chart-control-select ctrl-group-col" data-chartid="${chartId}">
            ${groupOptions}
          </select>
        </div>
      `;
    }

    // 2. Metric Selector(s)
    if (chartConfig.type === 'line' || chartConfig.type === 'bar' || chartConfig.type === 'pie') {
      const curVal = state.val_col || chartConfig.val_col;
      const valOptions = numCols.map(c => `<option value="${c}" ${c === curVal ? 'selected' : ''}>${c}</option>`).join('');
      html += `
        <div class="chart-control-item">
          <label><i class="fa-solid fa-chart-line"></i> Metric</label>
          <select class="chart-control-select ctrl-val-col" data-chartid="${chartId}">
            ${valOptions}
          </select>
        </div>
      `;
    } else if (chartConfig.type === 'multi_bar' || chartConfig.type === 'scatter') {
      const curVal1 = state.val1_col || chartConfig.val1_col;
      const curVal2 = state.val2_col || chartConfig.val2_col;
      const val1Options = numCols.map(c => `<option value="${c}" ${c === curVal1 ? 'selected' : ''}>${c}</option>`).join('');
      const val2Options = numCols.map(c => `<option value="${c}" ${c === curVal2 ? 'selected' : ''}>${c}</option>`).join('');

      html += `
        <div class="chart-control-item">
          <label><i class="fa-solid fa-chart-bar"></i> ${chartConfig.type === 'scatter' ? 'X Axis Metric' : 'Metric 1'}</label>
          <select class="chart-control-select ctrl-val1-col" data-chartid="${chartId}">
            ${val1Options}
          </select>
        </div>
        <div class="chart-control-item">
          <label><i class="fa-solid fa-chart-bar"></i> ${chartConfig.type === 'scatter' ? 'Y Axis Metric' : 'Metric 2'}</label>
          <select class="chart-control-select ctrl-val2-col" data-chartid="${chartId}">
            ${val2Options}
          </select>
        </div>
      `;
    }

    // 3. Aggregation Selector
    if (chartConfig.type !== 'scatter') {
      const curAgg = state.agg_type || chartConfig.agg_type || 'SUM';
      html += `
        <div class="chart-control-item">
          <label><i class="fa-solid fa-calculator"></i> Aggregation</label>
          <select class="chart-control-select ctrl-agg-type" data-chartid="${chartId}">
            <option value="SUM" ${curAgg === 'SUM' ? 'selected' : ''}>SUM (Total)</option>
            <option value="AVERAGE" ${curAgg === 'AVERAGE' ? 'selected' : ''}>AVERAGE (Mean)</option>
            <option value="COUNT" ${curAgg === 'COUNT' ? 'selected' : ''}>COUNT (Frequency)</option>
          </select>
        </div>
      `;
    }

    // 4. Local Filter Dropdowns
    const localFilterCols = (AppStore.activePayload.filters && AppStore.activePayload.filters.category_filters)
      ? AppStore.activePayload.filters.category_filters.map(f => f.column)
      : catCols.slice(0, 3);

    localFilterCols.forEach(catCol => {
      // Collect unique values for catCol from globalFilteredRecords
      const uniqueVals = Array.from(new Set(records.map(r => r[catCol]).filter(v => v !== null && v !== undefined && v !== ''))).sort();
      const selectedVal = (state.local_filters && state.local_filters[catCol]) ? state.local_filters[catCol] : '';

      const optHtml = [`<option value="">All ${catCol}s</option>`]
        .concat(uniqueVals.map(v => `<option value="${v}" ${v === selectedVal ? 'selected' : ''}>${v}</option>`))
        .join('');

      html += `
        <div class="chart-control-item">
          <label><i class="fa-solid fa-filter"></i> Filter: ${catCol}</label>
          <select class="chart-control-select ctrl-local-filter" data-chartid="${chartId}" data-col="${catCol}">
            ${optHtml}
          </select>
        </div>
      `;
    });

    // 5. Reset Button
    html += `
      <div class="chart-control-item">
        <button class="btn btn-outline" style="padding: 0.4rem 0.65rem; font-size: 0.78rem;" onclick="AppStore.resetChartLocalState('${chartId}')" title="Reset local controls for this chart">
          <i class="fa-solid fa-rotate-left"></i> Reset Chart
        </button>
      </div>
    `;

    html += '</div>';
    panel.html(html);

    // Attach local control change listeners
    panel.find('.chart-control-select').off('change').on('change', function() {
      const cId = $(this).data('chartid');
      const isLocalFilter = $(this).hasClass('ctrl-local-filter');

      if (isLocalFilter) {
        const col = $(this).data('col');
        const val = $(this).val();
        const curState = AppStore.getChartFilterState(cId, chartConfig);
        const updatedLocal = { ...curState.local_filters };
        if (val) {
          updatedLocal[col] = val;
        } else {
          delete updatedLocal[col];
        }
        AppStore.updateChartLocalState(cId, { local_filters: updatedLocal });
      } else {
        const groupCol = panel.find('.ctrl-group-col').val();
        const valCol = panel.find('.ctrl-val-col').val();
        const val1Col = panel.find('.ctrl-val1-col').val();
        const val2Col = panel.find('.ctrl-val2-col').val();
        const aggType = panel.find('.ctrl-agg-type').val();

        AppStore.updateChartLocalState(cId, {
          group_col: groupCol,
          val_col: valCol,
          val1_col: val1Col,
          val2_col: val2Col,
          agg_type: aggType
        });
      }
    });
  },

  updateSingleChart(chartConfig) {
    const chart = this.instances[chartConfig.id];
    if (chart) {
      this.setChartOptions(chart, chartConfig);
    }
    
    // Update card header text if dynamic
    if (chartConfig.title) {
      $(`#title_${chartConfig.id}`).text(chartConfig.title);
    }
    if (chartConfig.subtitle !== undefined) {
      $(`#subtitle_${chartConfig.id}`).text(chartConfig.subtitle);
    }
  },

  handleResize() {
    Object.values(ChartsEngine.instances).forEach(chart => {
      if (chart) chart.resize();
    });
  },

  setChartOptions(chart, config) {
    const colors = this.getThemeColors();
    let option = {
      color: this.colorPalette,
      backgroundColor: 'transparent',
      tooltip: {
        trigger: config.type === 'pie' ? 'item' : 'axis',
        backgroundColor: colors.tooltipBg,
        borderColor: colors.tooltipBorder,
        textStyle: { color: colors.tooltipText, fontFamily: 'Plus Jakarta Sans' },
        borderRadius: 10,
        shadowBlur: 10,
        shadowColor: 'rgba(0,0,0,0.2)'
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '3%',
        top: '15%',
        containLabel: true
      }
    };

    if (config.type === 'line') {
      option.xAxis = {
        type: 'category',
        data: config.x_axis,
        axisLine: { lineStyle: { color: colors.text } },
        axisLabel: { color: colors.text, rotate: config.x_axis.length > 10 ? 30 : 0 }
      };
      option.yAxis = {
        type: 'value',
        splitLine: { lineStyle: { color: colors.splitLine } },
        axisLabel: { color: colors.text }
      };
      option.series = config.series.map((s, idx) => ({
        ...s,
        type: 'line',
        smooth: true,
        symbolSize: 6,
        areaStyle: s.areaStyle ? {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(99, 102, 241, 0.5)' },
            { offset: 1, color: 'rgba(99, 102, 241, 0.02)' }
          ])
        } : null
      }));
    } else if (config.type === 'bar') {
      option.xAxis = {
        type: 'category',
        data: config.x_axis,
        axisLine: { lineStyle: { color: colors.text } },
        axisLabel: { color: colors.text, rotate: config.x_axis && config.x_axis.length > 8 ? 25 : 0 }
      };
      option.yAxis = {
        type: 'value',
        splitLine: { lineStyle: { color: colors.splitLine } },
        axisLabel: { color: colors.text }
      };
      option.series = config.series.map(s => ({
        ...s,
        type: 'bar',
        barMaxWidth: 36,
        itemStyle: {
          borderRadius: [6, 6, 0, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: '#6366f1' },
            { offset: 1, color: '#a855f7' }
          ])
        }
      }));
    } else if (config.type === 'pie') {
      option.series = [{
        type: 'pie',
        radius: ['45%', '75%'],
        avoidLabelOverlap: true,
        itemStyle: {
          borderRadius: 8,
          borderColor: 'transparent',
          borderWidth: 2
        },
        label: {
          show: true,
          color: colors.text,
          formatter: '{b}: {d}%'
        },
        data: config.series_data
      }];
    } else if (config.type === 'multi_bar') {
      option.legend = {
        data: config.series.map(s => s.name),
        textStyle: { color: colors.text },
        top: '0%'
      };
      option.xAxis = {
        type: 'category',
        data: config.x_axis,
        axisLine: { lineStyle: { color: colors.text } },
        axisLabel: { color: colors.text }
      };
      option.yAxis = {
        type: 'value',
        splitLine: { lineStyle: { color: colors.splitLine } },
        axisLabel: { color: colors.text }
      };
      option.series = config.series.map(s => ({
        ...s,
        type: 'bar',
        barMaxWidth: 24,
        itemStyle: { borderRadius: [4, 4, 0, 0] }
      }));
    } else if (config.type === 'scatter') {
      option.xAxis = {
        name: config.x_axis_name,
        type: 'value',
        splitLine: { lineStyle: { color: colors.splitLine } },
        axisLabel: { color: colors.text }
      };
      option.yAxis = {
        name: config.y_axis_name,
        type: 'value',
        splitLine: { lineStyle: { color: colors.splitLine } },
        axisLabel: { color: colors.text }
      };
      option.series = [{
        symbolSize: 10,
        data: config.series_data,
        type: 'scatter',
        itemStyle: { color: '#06b6d4' }
      }];
    }

    chart.setOption(option);
  },

  downloadChart(chartId) {
    const chart = this.instances[chartId];
    if (!chart) return;
    const url = chart.getDataURL({
      type: 'png',
      pixelRatio: 2,
      backgroundColor: document.documentElement.getAttribute('data-theme') === 'light' ? '#ffffff' : '#0a0e17'
    });
    const link = document.createElement('a');
    link.download = `${chartId}_export.png`;
    link.href = url;
    link.click();
  }
};
