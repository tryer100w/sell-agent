<script setup>
defineProps({
  jobs: { type: Array, default: () => [] },
});
</script>

<template>
  <div class="panel publish-panel">
    <div class="panel-head compact">
      <div><span class="panel-kicker">PUBLISH QUEUE</span><h2>小红书发布队列</h2></div>
      <span class="panel-tag">测试模式回执</span>
    </div>
    <div class="publish-list">
      <p v-if="!jobs.length" class="muted">暂无发布任务。内容运营可通过任务入口生成并发布笔记。</p>
      <div v-for="job in jobs" :key="job.id" class="publish-item">
        <strong>{{ job.id }}</strong>
        <span class="publish-status">{{ job.status }}</span>
        <small>{{ job.platform }} · {{ job.platform_note_id || '未生成笔记ID' }}</small>
      </div>
    </div>
  </div>
</template>
