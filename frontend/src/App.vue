<script setup>
import { computed, onMounted, ref } from 'vue';
import { store } from './stores/opsStore';
import AlertList from './components/AlertList.vue';
import CommandDeck from './components/CommandDeck.vue';
import HistoryList from './components/HistoryList.vue';
import IntegrationStatus from './components/IntegrationStatus.vue';
import KpiStrip from './components/KpiStrip.vue';
import PublishQueue from './components/PublishQueue.vue';
import ResultPanel from './components/ResultPanel.vue';
import RoleSidebar from './components/RoleSidebar.vue';
import TaskGrid from './components/TaskGrid.vue';

const {
  state, roles, storeInfo, currentRole, kpis, tasks, permissionSummary, historyItems,
  can, login, logout, restoreSession, selectStore, switchRole, loadExample, setCommand,
  setTab, selectSession, newSession, selectHistory, runTask, loadIntegrations,
  runCatalogSync, runCompetitorEvaluation, runInventoryCheck, resendAlert,
} = store;

const email = ref('ops@example.com');
const password = ref('Ops@2026!');
const loggingIn = ref(false);

const canSync = computed(() => can('catalog:sync'));
const canPush = computed(() => can('alert:push'));
const canEvaluate = computed(() => can('competitor:read'));
const canCheck = computed(() => can('stock:read'));

const activeSession = computed(() => state.sessions.find(item => item.id === state.activeSessionId) ?? null);

const ROLE_ACCENTS = {
  selection: 'var(--role-selection)',
  goods: 'var(--role-goods)',
  content: 'var(--role-content)',
  service: 'var(--role-service)',
  growth: 'var(--role-growth)',
};
const roleAccent = computed(() => ROLE_ACCENTS[state.roleId] || 'var(--accent)');

async function submitLogin() {
  loggingIn.value = true;
  await login({ email: email.value, password: password.value });
  loggingIn.value = false;
}

onMounted(async () => {
  const restored = await restoreSession();
  if (restored) await loadIntegrations();
});

function formatMarkdown(result) {
  const data = result?.result;
  if (!data) return '';
  const lines = [
    `# ${data.title}`,
    '',
    `- 店铺：${data.subtitle || ''}`,
    `- 身份：${data.role_name} · 任务：${data.task_name}`,
    `- 指令：${data.command}`,
    `- 结论：${data.verdict.label} — ${data.verdict.text}`,
    '- 数据来源：' + (data.data_sources?.join(', ') || '未标注'),
    '',
    '## 关键指标',
  ];
  data.metrics.forEach(item => lines.push(`- **${item.label}**：${item.value}（${item.note}）`));
  data.sections.forEach(section => {
    lines.push('', `## ${section.title}`);
    if (section.type === 'table') {
      lines.push('| ' + (section.headers || []).join(' | ') + ' |');
      lines.push('| ' + (section.headers || []).map(() => '---').join(' | ') + ' |');
      (section.rows || []).forEach(row => lines.push('| ' + row.join(' | ') + ' |'));
    } else if (section.type === 'steps') {
      (section.items || []).forEach((item, i) => lines.push(`${i + 1}. **${item.title}**：${item.detail}`));
    } else if (section.type === 'list') {
      (section.items || []).forEach(item => lines.push(`- **${item.label || ''}** ${item.text}`));
    } else if (section.type === 'code') {
      lines.push('```' + section.language, section.content, '```');
    } else {
      (section.content || []).forEach(line => lines.push(line));
    }
  });
  lines.push('', '## 执行轨迹');
  (data.trace || []).forEach(step => lines.push(`- ${step.label} · ${step.detail} · ${step.state} (${step.duration_ms ?? 0}ms)`));
  lines.push('', '## 风险提醒');
  (data.warnings || []).forEach(warning => lines.push(`- ${warning}`));
  lines.push('', '## 执行清单');
  (data.actions || []).forEach(item => lines.push(`- [${item.priority}] ${item.task} ｜ ${item.owner} ｜ ${item.deadline}`));
  lines.push('', `> 结论置信度：${data.confidence}`);
  return lines.join('\n');
}

function copyResult() {
  if (!state.result?.ok) return;
  if (navigator.clipboard) navigator.clipboard.writeText(formatMarkdown(state.result));
}

function exportResult() {
  if (!state.result?.ok) return;
  const blob = new Blob([formatMarkdown(state.result)], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${state.result.result.task_name}.md`;
  link.click();
  URL.revokeObjectURL(url);
}

function runSelectedTask(task) {
  loadExample(task);
  runTask();
}
</script>

<template>
  <div v-if="!state.authenticated" class="login-shell">
    <form class="login-card" @submit.prevent="submitLogin">
      <span class="panel-kicker">OPS AGENT · V3</span>
      <h1>登录工作台</h1>
      <p>使用账号登录后选择店铺；权限由服务端 membership 决定。</p>
      <label for="login-email">邮箱</label>
      <input id="login-email" v-model="email" type="email" autocomplete="username" aria-describedby="demo-account" required />
      <label for="login-password">密码</label>
      <input id="login-password" v-model="password" type="password" autocomplete="current-password" required />
      <button class="run-btn" type="submit" :disabled="loggingIn" :aria-busy="loggingIn">{{ loggingIn ? '正在登录…' : '登录工作台' }}</button>
      <small id="demo-account" class="login-demo">演示账号：ops@example.com / Ops@2026!</small>
      <p v-if="state.bootError" class="boot-error" role="alert">{{ state.bootError }}</p>
    </form>
  </div>

  <div v-else class="app-shell" :class="`role-${state.roleId}`" :style="{ '--role-accent': roleAccent }">
    <a class="skip-link" href="#main-content">跳到主要内容</a>
    <RoleSidebar
      :roles="roles"
      :current-role-id="state.roleId"
      :store-info="storeInfo"
      :role-count="roles.length"
      :task-count="tasks.length"
      @switch="switchRole"
    />

    <main id="main-content" class="workspace">
      <header class="topbar">
        <div class="breadcrumb">OPS AGENT <span>/</span> <b>{{ currentRole?.name || '加载中' }}</b></div>
        <div class="top-actions">
          <select class="store-select" aria-label="切换店铺" :value="state.storeId" @change="selectStore($event.target.value)">
            <option v-for="item in state.stores" :key="item.id" :value="item.id">{{ item.name }}</option>
          </select>
          <span class="status-message" role="status" aria-live="polite">{{ state.status }}</span>
          <select class="mobile-role-select" aria-label="切换运营身份" :value="state.roleId" @change="switchRole($event.target.value)">
            <option v-for="role in roles" :key="role.id" :value="role.id">{{ role.name }}</option>
          </select>
          <button class="icon-btn" @click="logout">退出</button>
        </div>
      </header>

      <p v-if="state.bootError" class="boot-error">后端连接失败：{{ state.bootError }}</p>

      <section class="hero">
        <div class="hero-main">
          <span class="eyebrow"><i></i> 电商运营多 Agent 工作台</span>
          <h1>把运营动作，变成<br><em>可直接执行</em>的任务。</h1>
          <p>{{ currentRole?.short || '正在从 API 加载角色配置…' }}</p>
        </div>
        <div class="hero-role-card">
          <span class="hero-glyph">{{ currentRole?.glyph || '·' }}</span>
          <div class="hero-role-meta">
            <strong>{{ currentRole?.tagline || 'ROLE LOADING' }}</strong>
            <span>{{ permissionSummary?.allowed?.length || 0 }} 项能力 · {{ permissionSummary?.denied?.length || 0 }} 项禁止</span>
          </div>
          <div class="hero-role-lines"></div>
        </div>
      </section>

      <KpiStrip :kpis="kpis" />

      <section class="console-grid">
        <div class="left-column">
          <CommandDeck
            :command="state.command"
            :running="state.running"
            :current-role="currentRole"
            :quick-tasks="tasks.slice(0, 4)"
            @update:command="setCommand"
            @run="runTask"
            @load-example="loadExample"
          />
          <TaskGrid
            :tasks="tasks"
            :selected-task-id="state.selectedTaskId"
            @load="loadExample"
            @run="runSelectedTask"
          />
          <div class="panel session-panel">
            <div class="panel-head compact">
              <div><span class="panel-kicker">AGENT SESSIONS</span><h2>会话与追问</h2></div>
              <button class="icon-btn" @click="newSession">新会话</button>
            </div>
            <div class="session-list">
              <button
                v-for="item in state.sessions"
                :key="item.id"
                class="session-item"
                :class="{ active: item.id === state.activeSessionId }"
                @click="selectSession(item.id)"
              >
                <strong>{{ item.title || '未命名会话' }}</strong>
                <small>{{ item.role_id }} · {{ item.status }} · {{ item.updated_at }}</small>
              </button>
              <p v-if="!state.sessions.length" class="muted">暂无会话。运行任务时会自动创建。</p>
              <small v-if="activeSession">当前会话：{{ activeSession.id }}</small>
            </div>
          </div>
          <HistoryList :items="historyItems" @select="selectHistory" />
        </div>

        <div class="right-column">
          <ResultPanel
            :result="state.result"
            :active-tab="state.activeTab"
            :permission-summary="permissionSummary"
            @tab="setTab"
            @copy="copyResult"
            @export="exportResult"
          />
        </div>
      </section>

      <section class="integration-grid-wrap">
        <IntegrationStatus
          :feishu-status="state.feishuStatus"
          :platforms="state.platforms"
          :catalog-sync="state.catalogSync"
          :can-sync="canSync"
          @sync="runCatalogSync()"
        />
        <AlertList
          :alerts="state.alerts"
          :can-push="canPush"
          :can-evaluate="canEvaluate"
          :can-check="canCheck"
          @push="resendAlert"
          @evaluate="runCompetitorEvaluation(true)"
          @inventory="runInventoryCheck(true)"
        />
        <PublishQueue :jobs="state.publishJobs" />
      </section>

      <footer class="page-foot">
        <span>拾光 OPS AGENT · Vue + FastAPI v3</span>
        <span>JWT 鉴权 · 店铺隔离 · 服务端运行历史</span>
      </footer>
    </main>
  </div>
</template>
