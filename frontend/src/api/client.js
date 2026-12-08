import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

export const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
});

export const api = {
  getHealth: () => apiClient.get('/health').then((r) => r.data),
  getDashboardSummary: () => apiClient.get('/dashboard/summary').then((r) => r.data),

  getSkus: (params = {}) => apiClient.get('/skus', { params }).then((r) => r.data),
  getSkuDetail: (skuCode, horizonDays = 30) =>
    apiClient.get(`/skus/${encodeURIComponent(skuCode)}`, { params: { horizon_days: horizonDays } }).then((r) => r.data),
  createSku: (payload) => apiClient.post('/skus', payload).then((r) => r.data),
  uploadSkusCsv: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return apiClient
      .post('/skus/upload-csv', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data);
  },

  getSuppliers: () => apiClient.get('/suppliers').then((r) => r.data),
  createSupplier: (payload) => apiClient.post('/suppliers', payload).then((r) => r.data),

  getOrders: (status = 'ALL') =>
    apiClient.get('/orders', { params: status === 'ALL' ? {} : { status } }).then((r) => r.data),
  decideOrder: (orderId, payload) =>
    apiClient.post(`/orders/${orderId}/decision`, payload).then((r) => r.data),

  runAgents: (payload = {}) => apiClient.post('/agents/run', payload).then((r) => r.data),
  getAgentLogs: (limit = 50) => apiClient.get('/agents/logs', { params: { limit } }).then((r) => r.data),

  runSimulation: (payload) => apiClient.post('/simulator/run', payload).then((r) => r.data),
  getSimulationHistory: () => apiClient.get('/simulator/history').then((r) => r.data),

  sendCopilotMessage: (payload) => apiClient.post('/copilot/chat', payload).then((r) => r.data),
  reseedDemoData: () => apiClient.post('/data/reseed').then((r) => r.data),

  exportInventoryCsvUrl: `${API_BASE}/skus/export/csv`,
  exportOrdersCsvUrl: `${API_BASE}/orders/export/csv`,
};
