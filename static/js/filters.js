/**
 * Filters Engine - Interactive real-time client-side filter engine
 */

const FiltersEngine = {
  getFilterAllLabel(colName) {
    if (!colName) return 'All Options';
    const name = colName.trim();
    const lower = name.toLowerCase();
    if (lower === 'product name') return 'All Products';
    if (lower === 'product category') return 'All Product Categories';
    if (lower === 'job role') return 'All Job Roles';
    if (lower === 'server node') return 'All Server Nodes';
    if (lower === 'customer segment') return 'All Customer Segments';
    if (lower.endsWith(' category')) return `All ${name.slice(0, -9)} Categories`;
    if (lower.endsWith('y')) return `All ${name.slice(0, -1)}ies`;
    if (lower.endsWith('s')) return `All ${name}`;
    return `All ${name}s`;
  },

  renderFilters(filtersMeta, containerId = 'filter-grid-container') {
    const container = document.getElementById(containerId);
    if (!container) return;
    container.innerHTML = '';

    if (!filtersMeta) return;

    // 1. Date Range Filter if present
    if (filtersMeta.date_filter) {
      const df = filtersMeta.date_filter;
      const itemEl = document.createElement('div');
      itemEl.className = 'filter-item';
      itemEl.innerHTML = `
        <label><i class="fa-solid fa-calendar-days"></i> ${df.column} (Date Range)</label>
        <div style="display: flex; gap: 0.5rem;">
          <input type="date" id="filter-date-start" class="filter-input" value="${df.min_date}" min="${df.min_date}" max="${df.max_date}">
          <input type="date" id="filter-date-end" class="filter-input" value="${df.max_date}" min="${df.min_date}" max="${df.max_date}">
        </div>
      `;
      container.appendChild(itemEl);
    }

    // 2. Category Filters
    if (filtersMeta.category_filters && filtersMeta.category_filters.length > 0) {
      filtersMeta.category_filters.forEach((catFilter, idx) => {
        const itemEl = document.createElement('div');
        itemEl.className = 'filter-item';
        const selectId = `filter-cat-${idx}`;
        const defaultText = this.getFilterAllLabel(catFilter.column);
        const optionsHtml = [`<option value="">${defaultText}</option>`]
          .concat(catFilter.options.map(opt => `<option value="${opt}">${opt}</option>`))
          .join('');

        itemEl.innerHTML = `
          <label><i class="fa-solid fa-tags"></i> ${catFilter.column}</label>
          <select id="${selectId}" class="filter-input cat-filter-select" data-col="${catFilter.column}">
            ${optionsHtml}
          </select>
        `;
        container.appendChild(itemEl);
      });
    }

    // 3. Global Search Filter
    const searchItem = document.createElement('div');
    searchItem.className = 'filter-item';
    searchItem.innerHTML = `
      <label><i class="fa-solid fa-magnifying-glass"></i> Search Keywords</label>
      <input type="text" id="filter-global-search" class="filter-input" placeholder="Type to filter rows...">
    `;
    container.appendChild(searchItem);

    // Attach listeners
    this.attachListeners();
  },

  attachListeners() {
    $('.filter-input').off('change input').on('change input', () => {
      this.applyFilters();
    });

    $('#btn-reset-filters').off('click').on('click', () => {
      $('.filter-input').val('');
      if (AppStore.activePayload && AppStore.activePayload.filters && AppStore.activePayload.filters.date_filter) {
        const df = AppStore.activePayload.filters.date_filter;
        $('#filter-date-start').val(df.min_date);
        $('#filter-date-end').val(df.max_date);
      }
      this.applyFilters();
    });
  },

  applyFilters() {
    if (!AppStore.activePayload || !AppStore.activePayload.table) return;

    let records = AppStore.activePayload.table.records;
    const dateStart = $('#filter-date-start').val();
    const dateEnd = $('#filter-date-end').val();
    const globalSearch = $('#filter-global-search').val() ? $('#filter-global-search').val().toLowerCase() : '';

    const dateCol = AppStore.activePayload.filters && AppStore.activePayload.filters.date_filter 
      ? AppStore.activePayload.filters.date_filter.column 
      : null;

    // Collect active category dropdown selections
    const activeCatFilters = [];
    $('.cat-filter-select').each(function() {
      const val = $(this).val();
      const col = $(this).data('col');
      if (val) {
        activeCatFilters.push({ col, val });
      }
    });

    // Filter records
    const filteredRecords = records.filter(row => {
      // Date filter check
      if (dateCol && row[dateCol]) {
        const rowDateStr = String(row[dateCol]).substring(0, 10);
        if (dateStart && rowDateStr < dateStart) return false;
        if (dateEnd && rowDateStr > dateEnd) return false;
      }

      // Category filter check
      for (const cf of activeCatFilters) {
        if (String(row[cf.col]) !== cf.val) return false;
      }

      // Global search check
      if (globalSearch) {
        const rowStr = Object.values(row).join(' ').toLowerCase();
        if (!rowStr.includes(globalSearch)) return false;
      }

      return true;
    });

    // Synchronize all dashboard components with filtered records
    AppStore.onFiltersApplied(filteredRecords);
  }
};

