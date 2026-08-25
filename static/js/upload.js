/**
 * Upload Engine - Handles modal, drag-n-drop file upload, sheet selection, and sample datasets
 */

const UploadEngine = {
  init() {
    this.attachModalEvents();
    this.attachDropzoneEvents();
    this.attachSampleEvents();
    this.attachSheetEvents();
  },

  attachModalEvents() {
    $('#btn-open-upload').on('click', () => {
      $('#upload-modal').addClass('active');
    });

    $('#btn-close-upload, .modal-backdrop').on('click', (e) => {
      if (e.target.id === 'upload-modal' || e.target.id === 'btn-close-upload' || $(e.target).closest('#btn-close-upload').length) {
        $('#upload-modal').removeClass('active');
      }
    });
  },

  attachDropzoneEvents() {
    const dropzone = $('#upload-dropzone');
    const fileInput = $('#file-input');

    fileInput.on('click', (e) => {
      e.stopPropagation();
    });

    dropzone.on('click', () => {
      fileInput[0].click();
    });

    dropzone.on('dragover dragenter', (e) => {
      e.preventDefault();
      dropzone.addClass('dragover');
    });

    dropzone.on('dragleave drop', (e) => {
      e.preventDefault();
      dropzone.removeClass('dragover');
    });

    dropzone.on('drop', (e) => {
      const files = e.originalEvent.dataTransfer.files;
      if (files.length > 0) {
        this.validateAndUpload(files[0]);
      }
    });

    fileInput.on('change', (e) => {
      if (e.target.files.length > 0) {
        this.validateAndUpload(e.target.files[0]);
      }
    });
  },

  validateAndUpload(file) {
    if (!file) return;

    const allowedExtensions = ['csv', 'xlsx', 'xls'];
    const fileName = file.name || '';
    const fileExt = fileName.split('.').pop().toLowerCase();

    if (!allowedExtensions.includes(fileExt)) {
      alert('Invalid file type. Allowed: .csv, .xlsx, .xls');
      $('#file-input').val('');
      return;
    }

    const maxSizeInBytes = 50 * 1024 * 1024; // 50MB
    if (file.size > maxSizeInBytes) {
      alert('File size exceeds maximum limit of 50MB');
      $('#file-input').val('');
      return;
    }

    this.handleFileUpload(file);
  },

  handleFileUpload(file) {
    const formData = new FormData();
    formData.append('file', file);

    $('#upload-dropzone').hide();
    $('#upload-loading').css('display', 'flex');

    $.ajax({
      url: '/api/upload',
      type: 'POST',
      data: formData,
      processData: false,
      contentType: false,
      success: (data) => {
        $('#upload-loading').hide();
        $('#upload-dropzone').show();
        $('#upload-modal').removeClass('active');
        $('#file-input').val('');
        AppStore.loadDashboardData(data);
      },
      error: (xhr) => {
        $('#upload-loading').hide();
        $('#upload-dropzone').show();
        $('#file-input').val('');
        const err = xhr.responseJSON ? xhr.responseJSON.message : 'Upload failed';
        alert(`Error: ${err}`);
      }
    });
  },

  attachSampleEvents() {
    $('.sample-chip').on('click', function() {
      $('.sample-chip').removeClass('active');
      $(this).addClass('active');
      const sampleId = $(this).data('sample');
      
      $.get(`/api/sample-data/${sampleId}`, (data) => {
        AppStore.loadDashboardData(data);
      }).fail((xhr) => {
        alert('Failed to load sample dataset');
      });
    });
  },

  attachSheetEvents() {
    $('#sheet-select').on('change', function() {
      const sheetName = $(this).val();
      if (!AppStore.activePayload) return;

      $.ajax({
        url: '/api/switch-sheet',
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
          filename: AppStore.activePayload.file_name,
          sheet_name: sheetName
        }),
        success: (data) => {
          AppStore.loadDashboardData(data);
        },
        error: () => {
          alert('Failed to switch sheet');
        }
      });
    });
  }
};
