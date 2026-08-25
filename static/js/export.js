/**
 * Export Engine - Handles PDF generation and CSV file downloads
 */

const ExportEngine = {
  exportToPDF() {
    const element = document.getElementById('dashboard-export-target');
    if (!element) return;

    const opt = {
      margin: [0.3, 0.3, 0.3, 0.3],
      filename: `${AppStore.activePayload ? AppStore.activePayload.file_name : 'dashboard'}_report.pdf`,
      image: { type: 'jpeg', quality: 0.98 },
      html2canvas: { scale: 2, useCORS: true, logging: false },
      jsPDF: { unit: 'in', format: 'letter', orientation: 'landscape' }
    };

    // Temporarily adjust background for clean PDF rendering
    const isDark = document.documentElement.getAttribute('data-theme') !== 'light';
    
    // Trigger html2pdf export
    html2pdf().set(opt).from(element).save().then(() => {
      console.log('PDF Export complete');
    });
  },

  downloadCSV() {
    window.location.href = '/api/export-csv';
  }
};
