<script setup>
import { computed } from 'vue';

const props = defineProps({
  result: { type: Object, default: null },
  activeTab: { type: String, default: 'result' },
  permissionSummary: { type: Object, default: null },
});

const emit = defineEmits(['tab', 'copy', 'export']);

const canExport = computed(() => Boolean(props.result?.ok));

function copyCode(code) {
  if (navigator.clipboard) navigator.clipboard.writeText(code);
}
</script>

<template>
  <div class="panel result-panel">
    <div class="result-toolbar">
      <div class="result-tabs" role="tablist" aria-label="结果视图">
        <button class="result-tab" :class="{ active: activeTab === 'result' }" role="tab" :aria-selected="activeTab === 'result'" @click="emit('tab', 'result')">执行结果</button>
        <button class="result-tab" :class="{ active: activeTab === 'trace' }" role="tab" :aria-selected="activeTab === 'trace'" @click="emit('tab', 'trace')">执行轨迹</button>
        <button class="result-tab" :class="{ active: activeTab === 'permission' }" role="tab" :aria-selected="activeTab === 'permission'" @click="emit('tab', 'permission')">权限边界</button>
      </div>
      <div class="result-actions">
        <button class="icon-btn" :disabled="!canExport" @click="emit('copy')">复制</button>
        <button class="icon-btn" :disabled="!canExport" @click="emit('export')">导出 MD</button>
      </div>
    </div>

    <div class="tab-panels">
      <div v-show="activeTab === 'result'" class="tab-panel">
        <div v-if="!result" class="empty-result">
          <div class="empty-orbit"><span></span><span></span><span>A</span></div>
          <h3>等待任务指令</h3>
          <p>从左侧任务库选择能力，或直接在上方输入自然语言指令。结果由后端 Agent 生成后统一展示在这里。</p>
          <div class="empty-hint">
            <span>01 识别任务</span><span>02 校验权限</span><span>03 读取数据</span><span>04 输出方案</span>
          </div>
        </div>

        <div v-else-if="!result.ok" class="error-result" :class="{ denied: result.denied }">
          <span class="error-mark">{{ result.denied ? '权限拦截' : '任务失败' }}</span>
          <h2>{{ result.denied ? '当前身份无执行权限' : '无法完成该任务' }}</h2>
          <p>{{ result.error }}</p>
          <div class="error-command">指令：{{ result.command || '空指令' }}</div>
          <div class="error-tips">
            <strong>建议操作</strong>
            <ul>
              <li>点击左侧任务库中的可用能力，载入合法示例指令。</li>
              <li>如需执行被拦截的任务，请切换到对应身份。</li>
              <li>输入中包含 SKU、订单号或预算数字时，识别更准确。</li>
            </ul>
          </div>
        </div>

        <div v-else class="result-content">
          <div class="result-head">
            <div class="result-kicker">
              <span class="result-role">{{ result.result.role_name }}</span>
              <span class="result-divider">/</span>
              <span>{{ result.result.task_name }}</span>
              <span class="result-time">{{ result.result.executed_at }}</span>
            </div>
            <h2>{{ result.result.title }}</h2>
            <p>{{ result.result.subtitle }}</p>
            <div class="verdict" :class="result.result.verdict.tone">
              <span class="verdict-dot"></span>
              <strong>{{ result.result.verdict.label }}</strong>
              <span>{{ result.result.verdict.text }}</span>
            </div>
          </div>

          <div class="metric-strip">
            <div v-for="metric in result.result.metrics" :key="metric.label" class="mini-metric">
              <small>{{ metric.label }}</small>
              <strong>{{ metric.value }}</strong>
              <span>{{ metric.note }}</span>
            </div>
          </div>

          <div class="result-sections">
            <section v-for="section in result.result.sections" :key="section.title" class="result-section">
              <h4>{{ section.title }}</h4>
              <div v-if="section.type === 'table'" class="table-scroll">
                <table>
                  <thead><tr><th v-for="header in section.headers" :key="header" scope="col">{{ header }}</th></tr></thead>
                  <tbody>
                    <tr v-for="(row, rowIndex) in section.rows" :key="rowIndex">
                      <td v-for="(cell, cellIndex) in row" :key="cellIndex">{{ cell }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <ol v-else-if="section.type === 'steps'" class="step-list">
                <li v-for="(step, index) in section.items" :key="step.title">
                  <span class="step-num">{{ index + 1 }}</span>
                  <div><strong>{{ step.title }}</strong><p>{{ step.detail }}</p></div>
                </li>
              </ol>
              <ul v-else-if="section.type === 'list'" class="insight-list">
                <li v-for="item in section.items" :key="item.label || item.text" :class="item.tone ? `tone-${item.tone}` : ''">
                  <strong v-if="item.label">{{ item.label }}</strong>
                  <span>{{ item.text }}</span>
                </li>
              </ul>
              <div v-else-if="section.type === 'code'" class="code-block">
                <div class="code-bar"><span>{{ section.language }}</span><button class="code-copy" @click="copyCode(section.content)">复制</button></div>
                <pre><code>{{ section.content }}</code></pre>
              </div>
              <div v-else class="text-block">
                <p v-for="(paragraph, index) in section.content" :key="index">{{ paragraph }}</p>
              </div>
            </section>
          </div>

          <section v-if="result.result.warnings?.length" class="result-section warning-section">
            <h4>风险提醒</h4>
            <ul><li v-for="warning in result.result.warnings" :key="warning">{{ warning }}</li></ul>
          </section>

          <section v-if="result.result.actions?.length" class="action-section">
            <div class="action-head">
              <div><span class="action-kicker">执行清单</span><h4>下一步直接照做</h4></div>
              <span class="confidence">结论置信度 · {{ result.result.confidence }}</span>
            </div>
            <div class="action-grid">
              <div v-for="action in result.result.actions" :key="action.task" class="action-card">
                <span class="priority" :class="`p-${action.priority}`">{{ action.priority }}</span>
                <strong>{{ action.task }}</strong>
                <div class="action-meta"><span>{{ action.owner }}</span><time>{{ action.deadline }}</time></div>
              </div>
            </div>
          </section>
        </div>
      </div>

      <div v-show="activeTab === 'trace'" class="tab-panel" role="tabpanel">
        <template v-if="result?.ok">
          <div class="trace-command"><span>原始指令</span><code>{{ result.result.command }}</code></div>
          <div
            v-for="(step, index) in result.result.trace"
            :key="`${step.label}-${index}`"
            class="trace-step"
            :class="step.state"
          >
            <span class="trace-num">{{ String(index + 1).padStart(2, '0') }}</span>
            <div><strong>{{ step.label }}</strong><p>{{ step.detail }}</p></div>
            <span class="trace-state">{{ step.state === 'done' ? '完成' : step.state === 'error' ? '失败' : step.state === 'skipped' ? '跳过' : '进行中' }} · {{ step.duration_ms ?? 0 }}ms</span>
          </div>
        </template>
        <p v-else class="muted">运行任务后，这里会展示后端 Agent 的执行轨迹。</p>
      </div>

      <div v-show="activeTab === 'permission'" class="tab-panel">
        <div v-if="permissionSummary" class="permission-panel">
          <div class="permission-block">
            <h4>可访问能力</h4>
            <div class="permission-chips">
              <span v-for="item in permissionSummary.allowed" :key="item" class="permission-chip allow">{{ item }}</span>
            </div>
          </div>
          <div class="permission-block">
            <h4>跨角色限制</h4>
            <div class="permission-chips">
              <span v-for="item in permissionSummary.denied" :key="item" class="permission-chip deny">{{ item }}</span>
            </div>
          </div>
          <div class="permission-block">
            <h4>本身份任务边界</h4>
            <ul class="permission-tasks"><li v-for="task in permissionSummary.tasks" :key="task">{{ task }}</li></ul>
          </div>
          <p class="permission-note">权限数据由后端提供，任务执行前会在服务端再次校验。</p>
        </div>
        <p v-else class="muted">正在加载权限配置…</p>
      </div>
    </div>
  </div>
</template>
