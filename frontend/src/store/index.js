import { defineStore } from 'pinia';
import axios from 'axios';

const api = axios.create({ baseURL: 'http://localhost:8000' });

export const useAppStore = defineStore('app', {
  state: () => ({
    output: '',
    logs: '',
    execTime: 0,
    errors: null,
    drafts: []
  }),
  actions: {
    async runCode(code, input_data) {
      this.output = 'Running...';
      this.logs = '';
      this.errors = null;
      try {
        const res = await api.post('/run', { code, input_data });
        this.output = JSON.stringify(res.data.output, null, 2);
        this.execTime = res.data.execution_time;
        this.logs = res.data.stdout;
        this.errors = res.data.error || res.data.stderr || null;
      } catch (e) {
        this.errors = String(e);
      }
    },
    async fetchDrafts() {
      const res = await api.get('/drafts');
      this.drafts = res.data;
    },
    async saveDraft(code) {
      await api.post('/save-draft', { code });
      await this.fetchDrafts();
    },
    async loadDraft(filename) {
      const res = await api.get(`/draft/${filename}`);
      return res.data.code;
    }
  }
});
