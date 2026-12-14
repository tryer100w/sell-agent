<script setup>
defineProps({
  alerts: { type: Array, default: () => [] },
  canPush: { type: Boolean, default: false },
  canEvaluate: { type: Boolean, default: false },
  canCheck: { type: Boolean, default: false },
});

const emit = defineEmits(['push', 'evaluate', 'inventory']);
</script>

<template>
  <div class="panel alert-panel">
    <div class="panel-head compact">
      <div><span class="panel-kicker">ALERT CENTER</span><h2>竞品与库存预警</h2></div>
      <div class="alert-actions">
        <button class="icon-btn" :disabled="!canEvaluate" title="需要 competitor:read 能力" @click="emit('evaluate')">评估竞品</button>
        <button class="icon-btn" :disabled="!canCheck" title="需要 stock:read 能力" @click="emit('inventory')">检查库存</button>
      </div>
    </div>
    <div class="alert-list">
      <p v-if="!alerts.length" class="muted">暂无预警。可点击“评估竞品”或“检查库存”。</p>
      <div v-for="alert in alerts" :key="alert.id" class="alert-item">
        <div class="alert-main">
          <span class="alert-severity" :class="`sev-${alert.severity}`">{{ alert.severity }}</span>
          <strong>{{ alert.title }}</strong>
          <p>{{ alert.message }}</p>
        </div>
        <div class="alert-side">
          <small>{{ alert.type }} · {{ alert.sku }}</small>
          <button class="icon-btn" :disabled="!canPush" title="需要 alert:push 能力" @click="emit('push', alert.id)">重推</button>
        </div>
      </div>
    </div>
  </div>
</template>
