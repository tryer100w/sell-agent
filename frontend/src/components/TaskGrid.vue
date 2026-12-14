<script setup>
defineProps({
  tasks: { type: Array, required: true },
  selectedTaskId: { type: String, default: null },
});

const emit = defineEmits(['load', 'run']);
</script>

<template>
  <div class="panel task-panel">
    <div class="panel-head">
      <div>
        <span class="panel-kicker">ROLE CAPABILITIES</span>
        <h2>当前身份任务库</h2>
      </div>
      <span class="panel-tag">来自后端权限配置</span>
    </div>
    <div class="task-grid">
      <article
        v-for="(task, index) in tasks"
        :key="task.id"
        class="task-card"
        :class="{ selected: selectedTaskId === task.id }"
        :style="{ animationDelay: `${index * 55}ms` }"
        @click="emit('load', task)"
      >
        <div class="task-card-top">
          <span class="task-index">0{{ index + 1 }}</span>
          <span class="task-permission">{{ task.permission }}</span>
        </div>
        <h3>{{ task.name }}</h3>
        <p>{{ task.description }}</p>
        <div class="task-card-bottom">
          <span class="task-example">例：{{ task.example }}</span>
          <button class="task-run" @click.stop="emit('run', task)">运行 →</button>
        </div>
      </article>
    </div>
  </div>
</template>
