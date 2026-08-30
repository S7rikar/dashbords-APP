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
        <div class="chart-header" style="justify-content: flex-end; margin-bottom: 0.2rem; min-height: 24px;">
          <div class="chart-actions">
            <button class="chart-btn" onclick="ChartsEngine.downloadChart('${chartConfig.id}')" title="Download PNG">
              <i class="fa-solid fa-download"></i>
            </button>
          </div>
        </div>
        <div class="chart-container" id="${chartConfig.id}"></div>
      `;

      container.appendChild(cardEl);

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
    return;
  },

  updateSingleChart(chartConfig) {
    const chart = this.instances[chartConfig.id];
    if (chart) {
      this.setChartOptions(chart, chartConfig);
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
        trigger: 'axis',
        backgroundColor: colors.tooltipBg,
        borderColor: colors.tooltipBorder,
        textStyle: { color: colors.tooltipText, fontFamily: 'Plus Jakarta Sans' },
        borderRadius: 10,
        shadowBlur: 10,
        shadowColor: 'rgba(0,0,0,0.2)'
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
        symbolSize: 6
      }));
    } else if (config.type === 'bar_line' || (config.series && config.series.length > 1)) {
      const isDark = document.documentElement.getAttribute('data-theme') !== 'light';
      const titleColor = isDark ? '#f8fafc' : '#000000';
      const labelColor = isDark ? '#94a3b8' : '#333333';
      const splitLineColor = isDark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(0, 0, 0, 0.06)';

      option.title = {
        text: config.title,
        left: 'center',
        top: '2%',
        textStyle: {
          color: titleColor,
          fontSize: 16,
          fontWeight: 'bold',
          fontFamily: "'Plus Jakarta Sans', sans-serif"
        }
      };

      option.legend = {
        show: true,
        bottom: '2%',
        left: 'center',
        data: [
          { name: 'Series1', icon: 'rect' },
          { name: 'Normal (bell) curve fit', icon: 'line' }
        ],
        textStyle: {
          color: labelColor,
          fontSize: 11,
          fontWeight: 'bold'
        }
      };

      option.grid = {
        left: '8%',
        right: '5%',
        top: '18%',
        bottom: '18%',
        containLabel: true
      };

      option.xAxis = {
        type: 'category',
        data: config.x_axis,
        name: config.x_axis_name || '',
        nameLocation: 'middle',
        nameGap: 30,
        nameTextStyle: {
          color: titleColor,
          fontWeight: 'bold',
          fontSize: 11
        },
        axisLine: { lineStyle: { color: labelColor } },
        axisLabel: {
          color: labelColor,
          fontSize: 11,
          rotate: 0
        }
      };

      option.yAxis = {
        type: 'value',
        name: config.y_axis_name || 'Headcount',
        nameLocation: 'middle',
        nameGap: 35,
        nameTextStyle: {
          color: titleColor,
          fontWeight: 'bold',
          fontSize: 11
        },
        axisLine: { show: false },
        axisLabel: { color: labelColor, fontSize: 11 },
        splitLine: { lineStyle: { color: splitLineColor } }
      };

      option.series = config.series.map(s => {
        if (s.type === 'line') {
          return {
            name: s.name || 'Normal (bell) curve fit',
            type: 'line',
            data: s.data,
            smooth: true,
            symbol: 'none',
            lineStyle: { type: 'dashed', color: '#ef4444', width: 2.5 },
            itemStyle: { color: '#ef4444' }
          };
        } else {
          return {
            name: s.name || 'Series1',
            type: 'bar',
            data: s.data,
            barMaxWidth: 48,
            itemStyle: s.itemStyle || { color: '#38bdf8' }
          };
        }
      });
    } else if (config.type === 'bar') {
      option.xAxis = {
        type: 'category',
        data: config.x_axis,
        axisLabel: { color: '#94a3b8', fontSize: 11 }
      };

      option.yAxis = {
        type: 'value',
        axisLabel: { color: '#94a3b8' },
        splitLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.1)' } }
      };

      option.series = config.series.map(s => ({
        ...s,
        type: 'bar',
        barMaxWidth: 36,
        itemStyle: s.itemStyle || {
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
