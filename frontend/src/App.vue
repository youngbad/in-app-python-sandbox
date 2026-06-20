<template>
  <div class="main-layout">
    <header class="top-nav">
      <h1>Insurance Premium PoC</h1>
      <button class="toggle-btn" @click="showSandbox = !showSandbox">
        <span v-if="showSandbox">✕ Close Sandbox</span>
        <span v-else>⚙ Sandbox View</span>
      </button>
    </header>
    
    <div class="content-wrapper">
      <!-- FRONTEND APP -->
      <div class="app-panel" :class="{ 'half-width': showSandbox }">
        <div class="card">
          <h2>Car Insurance Quote</h2>
          <p class="subtitle">Fill out the details to calculate your premium via our Python Engine.</p>
          
          <div class="form-group">
            <label>Driver Age</label>
            <input type="number" v-model="form.age" />
          </div>
          <div class="form-group">
            <label>Vehicle Type</label>
            <select v-model="form.vehicleType">
              <option value="sedan">Sedan</option>
              <option value="sports">Sports Car</option>
              <option value="suv">SUV</option>
              <option value="truck">Truck</option>
            </select>
          </div>
          <div class="form-group">
            <label>Coverage Amount ($)</label>
            <input type="number" v-model="form.coverage" step="10000" />
          </div>
          <div class="form-group checkbox-group">
            <input type="checkbox" id="history" v-model="form.hasHistory" />
            <label for="history">No accidents in last 5 years</label>
          </div>
          
          <button class="primary-btn" @click="calculatePremium" :disabled="isCalculating">
            {{ isCalculating ? 'Calculating...' : 'Calculate Premium' }}
          </button>

          <div v-if="premiumResult" class="result-card">
            <h3>Calculated Premium</h3>
            <div class="price">{{ premiumResult.premium }} {{ premiumResult.currency }}</div>
          </div>
          
          <div v-if="store.errors" class="error-card">
            <strong>Engine Error:</strong> {{ store.errors }}
          </div>
        </div>
      </div>

      <!-- SANDBOX VIEW -->
      <div class="sandbox-panel" v-show="showSandbox">
        <div class="toolbar">
          <button @click="handleRunSandbox" class="play-btn">▶ Run Sandbox</button>
          <button @click="handleSaveDraft">Save Draft</button>
          <select v-model="selectedDraft" @change="handleLoadDraft">
            <option value="">-- Load Draft --</option>
            <option v-for="d in store.drafts" :key="d.id" :value="d.filename">{{ d.filename }}</option>
          </select>
          <span class="info-text">Code executed securely in Python backend.</span>
        </div>
        
        <div class="editor-section">
          <div class="editor-col" style="flex: 2;">
            <div class="header-label">Python Execution Logic</div>
            <div ref="editorCodeContainer" class="monaco-host"></div>
          </div>
          <div class="editor-col">
            <div class="header-label">Payload (Read-only / Syncs with Form)</div>
            <div ref="editorInputContainer" class="monaco-host"></div>
          </div>
        </div>
        
        <div class="output-section">
          <div class="output-col">
            <div class="header-label">Response JSON</div>
            <pre class="box">{{ store.output }}</pre>
          </div>
          <div class="output-col">
            <div class="header-label">Execution Log ({{ store.execTime }}s)</div>
            <pre class="box" :class="{ 'error-text': store.errors }">{{ store.errors ? 'ERRORS:\n' + store.errors + '\n\n' : '' }}STDOUT:\n{{ store.logs }}</pre>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, shallowRef, watch, nextTick } from 'vue';
import * as monaco from 'monaco-editor';
import { useAppStore } from './store/index.js';

const store = useAppStore();

const showSandbox = ref(false);
const isCalculating = ref(false);

const form = reactive({
  age: 30,
  vehicleType: 'sedan',
  coverage: 100000,
  hasHistory: true
});

const premiumResult = ref(null);

const defaultCode = `def transform(data):
    base_premium = 500
    age = int(data.get("age", 30))
    coverage = float(data.get("coverage", 100000))
    vehicle_type = data.get("vehicleType", "sedan")
    has_history = data.get("hasHistory", False)

    # Risk analysis based on age
    if age < 25:
        base_premium += 200
        print("Log: High risk age bracket (+200)")

    # Vehicle type adjustment
    if vehicle_type == "sports":
        base_premium += 300
        print("Log: Sports car surcharge (+300)")

    # Insurance history multiplier
    if has_history:
        base_premium *= 0.8  # 20% discount
        print("Log: Safe driver discount applied (x0.8)")
    else:
        base_premium *= 1.2  # 20% penalty
        print("Log: Lack of history penalty applied (x1.2)")
    
    # Coverage calculation
    premium = base_premium + (coverage * 0.001)
    
    print(f"Log: Final premium calculated: {premium}")

    return {
        "premium": round(premium, 2),
        "currency": "USD"
    }
`;

const activeCode = ref(defaultCode);

const editorCodeContainer = ref(null);
const editorInputContainer = ref(null);
const editorCode = shallowRef(null);
const editorInput = shallowRef(null);
const selectedDraft = ref("");

onMounted(async () => {
  await store.fetchDrafts();
});

watch(showSandbox, async (val) => {
  if (val && !editorCode.value) {
    await nextTick();
    initMonaco();
  }
});

watch(form, (newVal) => {
  if (editorInput.value) {
    editorInput.value.setValue(JSON.stringify(newVal, null, 2));
  }
}, { deep: true });

function initMonaco() {
  editorCode.value = monaco.editor.create(editorCodeContainer.value, {
    value: activeCode.value,
    language: 'python',
    theme: 'vs-dark',
    automaticLayout: true,
    minimap: { enabled: false }
  });
  
  editorCode.value.onDidChangeModelContent(() => {
    activeCode.value = editorCode.value.getValue();
  });
  
  editorInput.value = monaco.editor.create(editorInputContainer.value, {
    value: JSON.stringify(form, null, 2),
    language: 'json',
    theme: 'vs-dark',
    automaticLayout: true,
    minimap: { enabled: false },
    readOnly: true
  });
}

const calculatePremium = async () => {
  isCalculating.value = true;
  premiumResult.value = null;
  
  const payload = JSON.stringify(form);

  await store.runCode(activeCode.value, payload);
  
  if (!store.errors) {
    try {
      let rawOutput = store.output;
      // if output is a string, try parsing it
      const resObj = typeof rawOutput === 'string' ? JSON.parse(rawOutput) : rawOutput;
      
      if (resObj && resObj.premium !== undefined) {
         premiumResult.value = resObj;
      } else {
         store.errors = "Engine executed correctly, but didn't return 'premium' field. Check Sandbox output.";
      }
    } catch(e) {
      store.errors = "Could not parse output as JSON.";
    }
  }
  isCalculating.value = false;
};

const handleRunSandbox = () => {
  calculatePremium();
};

const handleSaveDraft = async () => {
  try {
    await store.saveDraft(activeCode.value);
    alert("Draft saved successfully!");
  } catch(e) {
    alert("Error saving: " + e);
  }
};

const handleLoadDraft = async () => {
  if (!selectedDraft.value) return;
  const code = await store.loadDraft(selectedDraft.value);
  activeCode.value = code;
  if (editorCode.value) {
    editorCode.value.setValue(code);
  }
};
</script>

<style>
:root {
  --bg: #f5f7fa;
  --card-bg: #fff;
  --text: #2c3e50;
  --primary: #4f46e5;
  --primary-hover: #3b33d0;
  --border: #e2e8f0;
}
body { margin: 0; background-color: var(--bg); color: var(--text); font-family: 'Inter', 'Segoe UI', sans-serif; }
.main-layout { display: flex; flex-direction: column; height: 100vh; }
.top-nav { background: var(--primary); color: #fff; padding: 15px 25px; display: flex; justify-content: space-between; align-items: center; box-shadow: 0 2px 4px rgba(0,0,0,0.1); z-index: 10; }
.top-nav h1 { margin: 0; font-size: 20px; font-weight: 600; }
.toggle-btn { background: rgba(255,255,255,0.2); color: white; border: 1px solid rgba(255,255,255,0.4); padding: 8px 16px; border-radius: 6px; cursor: pointer; font-size: 14px; transition: 0.2s; font-weight: 500;}
.toggle-btn:hover { background: rgba(255,255,255,0.3); }

.content-wrapper { display: flex; flex: 1; overflow: hidden; }

.app-panel { flex: 1; padding: 40px 20px; display: flex; flex-direction: column; align-items: center; overflow-y: auto; transition: width 0.3s; }
.app-panel.half-width { max-width: 450px; background: #fff; padding-top: 30px; box-shadow: 2px 0 10px rgba(0,0,0,0.05); z-index: 5; }
.app-panel.half-width .card { box-shadow: none; border: 1px solid var(--border); }

.card { background: var(--card-bg); padding: 35px; border-radius: 12px; box-shadow: 0 4px 20px rgba(0,0,0,0.08); width: 100%; max-width: 500px; box-sizing: border-box; }
.card h2 { margin-top: 0; color: var(--primary); font-size: 24px; margin-bottom: 5px; }
.subtitle { color: #64748b; font-size: 14px; margin-bottom: 25px; }

.form-group { margin-bottom: 18px; display: flex; flex-direction: column; }
.form-group label { margin-bottom: 6px; font-weight: 600; font-size: 13px; color: #475569; text-transform: uppercase; letter-spacing: 0.5px; }
.form-group input[type="number"], .form-group select { padding: 12px; border: 1px solid var(--border); border-radius: 6px; font-size: 15px; color: #334155; transition: 0.2s; background: #f8fafc; }
.form-group input:focus, .form-group select:focus { outline: none; border-color: var(--primary); background: #fff; box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.1); }

.checkbox-group { flex-direction: row; align-items: center; background: #f8fafc; padding: 12px; border-radius: 6px; border: 1px solid var(--border); margin-top: 10px; }
.checkbox-group input { margin-right: 12px; width: 18px; height: 18px; cursor: pointer; }
.checkbox-group label { margin-bottom: 0; cursor: pointer; text-transform: none; font-size: 14px; letter-spacing: 0; color: #334155; font-weight: 500;}

.primary-btn { background: var(--primary); color: white; border: none; padding: 14px; width: 100%; border-radius: 6px; font-size: 16px; font-weight: 600; cursor: pointer; margin-top: 15px; transition: 0.2s; box-shadow: 0 4px 6px rgba(79, 70, 229, 0.2); }
.primary-btn:hover { background: var(--primary-hover); transform: translateY(-1px); box-shadow: 0 6px 8px rgba(79, 70, 229, 0.3); }
.primary-btn:active { transform: translateY(0); }
.primary-btn:disabled { background: #94a3b8; cursor: not-allowed; transform: none; box-shadow: none; }

.result-card { margin-top: 25px; padding: 25px 20px; background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; text-align: center; }
.result-card h3 { margin: 0 0 10px 0; color: #166534; font-size: 15px; font-weight: 600; text-transform: uppercase;}
.price { font-size: 32px; font-weight: 800; color: #15803d; }
.error-card { margin-top: 20px; padding: 15px; background: #fef2f2; border: 1px solid #fecaca; color: #b91c1c; border-radius: 8px; font-size: 14px; line-height: 1.5; }

.sandbox-panel { flex: 1; display: flex; flex-direction: column; background: #1e1e1e; min-width: 0; border-left: 1px solid #444; box-shadow: -5px 0 15px rgba(0,0,0,0.1); }
.toolbar { padding: 12px 15px; background: #252526; display: flex; gap: 12px; align-items: center; border-bottom: 1px solid #3c3c3c;}
.toolbar button, .toolbar select { padding: 8px 14px; background: #3c3c3c; color: #eee; border: 1px solid #555; border-radius: 4px; cursor: pointer; font-size: 13px; font-weight: 500; transition: 0.2s;}
.toolbar button:hover { background: #4a4a4a; }
.toolbar .play-btn { background: #047857; border-color: #065f46; color: white; }
.toolbar .play-btn:hover { background: #059669; }
.info-text { margin-left: auto; color: #888; font-size: 12px; }

.editor-section { flex: 3; display: flex; }
.editor-col { flex: 1; display: flex; flex-direction: column; border-right: 1px solid #333; border-bottom: 1px solid #333; min-width: 0; }
.header-label { background: #2d2d30; color: #d4d4d4; font-size: 11px; padding: 6px 12px; border-bottom: 1px solid #3c3c3c; text-transform: uppercase; letter-spacing: 0.5px; font-family: monospace;}
.monaco-host { flex: 1; min-height: 150px; }

.output-section { flex: 2; display: flex; border-top: 1px solid #000; }
.output-col { flex: 1; display: flex; flex-direction: column; border-right: 1px solid #333; min-width: 0;}
.box { flex: 1; background: #1e1e1e; color: #d4d4d4; padding: 12px; margin: 0; font-family: 'Consolas', monospace; font-size: 13px; white-space: pre-wrap; overflow-y: auto; }
.error-text { color: #ef4444 !important; }
</style>
