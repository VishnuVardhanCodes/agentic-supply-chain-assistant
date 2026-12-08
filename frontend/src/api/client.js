import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

export const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
});

export const api = {
  getHealth: () => apiClient.get('/health').then((r) => r.data),
  loadDemoData: () => apiClient.post('/data/load-demo').then((r) => r.data),

  uploadDatasets: ({ inventoryFile, salesFile, suppliersFile }) => {
    const formData = new FormData();
    if (inventoryFile) formData.append('inventory_file', inventoryFile);
    if (salesFile) formData.append('sales_file', salesFile);
    if (suppliersFile) formData.append('suppliers_file', suppliersFile);
    return apiClient
      .post('/data/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data);
  },

  getInventoryStatus: () => apiClient.get('/inventory/status').then((r) => r.data),
  getSkuMemory: (skuId) =>
    apiClient.get(`/skus/${encodeURIComponent(skuId)}/memory`).then((r) => r.data),

  runReplenishment: () => apiClient.post('/agents/run-replenishment').then((r) => r.data),
  simulateDisruption: (payload) =>
    apiClient.post('/disruptions/simulate', payload).then((r) => r.data),

  getOrders: (status = 'ALL') =>
    apiClient
      .get('/orders', { params: status === 'ALL' ? {} : { status } })
      .then((r) => r.data),
  decideOrder: (poId, payload) =>
    apiClient.post(`/orders/${encodeURIComponent(poId)}/decision`, payload).then((r) => r.data),

  runBenchmark: ({ periods = 30, demand_surge_pct = 25, lead_time_shock = 0 } = {}) =>
    apiClient
      .post('/simulation/benchmark', null, {
        params: { periods, demand_surge_pct, lead_time_shock },
      })
      .then((r) => r.data),

  sendChat: (message) => apiClient.post('/chat', { message }).then((r) => r.data),

  downloadReport: async (format = 'csv') => {
    const res = await apiClient.get('/reports/export', {
      params: { format },
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', format === 'pdf' ? 'supply_chain_report.pdf' : 'supply_chain_report.csv');
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
