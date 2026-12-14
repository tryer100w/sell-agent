<script setup>
defineProps({
  feishuStatus: { type: Object, default: null },
  platforms: { type: Array, default: () => [] },
  catalogSync: { type: Object, default: null },
  canSync: { type: Boolean, default: false },
});

const emit = defineEmits(['sync']);
</script>

<template>
  <div class="panel integration-panel">
    <div class="panel-head compact">
      <div><span class="panel-kicker">INTEGRATIONS</span><h2>外部集成状态</h2></div>
      <button class="icon-btn" :disabled="!canSync" title="需要 catalog:sync 能力" @click="emit('sync')">同步选品数据</button>
    </div>
    <div class="integration-grid">
      <div class="integration-card">
        <span class="integration-label">飞书推送</span>
        <strong>{{ feishuStatus?.mode === 'test' ? '测试模式' : 'Webhook 模式' }}</strong>
        <small>{{ feishuStatus?.configured ? '已配置' : '未配置凭证，使用测试回执' }}</small>
      </div>
      <div class="integration-card">
        <span class="integration-label">最近同步</span>
        <strong>{{ catalogSync?.source || '尚未同步' }}</strong>
        <small>{{ catalogSync ? `${catalogSync.records} 条 · ${catalogSync.platform}` : '点击右上角发起同步' }}</small>
      </div>
      <div class="integration-card">
        <span class="integration-label">发布平台</span>
        <strong>小红书已启用</strong>
        <small>{{ platforms.length }} 个平台登记，其余为接口预留</small>
      </div>
    </div>
  </div>
</template>
