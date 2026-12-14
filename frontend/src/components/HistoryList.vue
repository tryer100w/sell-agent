<script setup>
defineProps({
  items: { type: Array, required: true },
});

const emit = defineEmits(['select']);
</script>

<template>
  <div class="panel history-panel">
    <div class="panel-head compact">
      <div>
        <span class="panel-kicker">TASK ARCHIVE</span>
        <h2>执行记录</h2>
      </div>
      <span class="panel-tag">服务端运行历史</span>
    </div>
    <div class="history-list">
      <p v-if="!items.length" class="muted">暂无执行记录。运行一个任务后会自动归档在这里。</p>
      <button
        v-for="(item, index) in items"
        :key="`${item.time}-${index}`"
        class="history-item"
        @click="emit('select', item)"
      >
        <span class="history-dot" :class="item.payload.ok ? 'success' : 'error'"></span>
        <span class="history-text">
          <strong>{{ item.payload.ok ? item.payload.result.task_name : '被拒绝 / 未完成' }}</strong>
          <small>{{ item.payload.command }}</small>
        </span>
        <time>{{ item.time }}</time>
      </button>
    </div>
  </div>
</template>
