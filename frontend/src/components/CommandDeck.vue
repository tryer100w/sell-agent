<script setup>
defineProps({
  command: { type: String, default: '' },
  running: { type: Boolean, default: false },
  currentRole: { type: Object, default: null },
  quickTasks: { type: Array, default: () => [] },
});

const emit = defineEmits(['update:command', 'run', 'load-example']);
</script>

<template>
  <div class="panel command-panel">
    <div class="panel-head">
      <div>
        <span class="panel-kicker">UNIFIED TASK ENTRY</span>
        <h2>统一任务入口</h2>
      </div>
      <span class="panel-tag">自然语言 / 任务卡片</span>
    </div>
    <div class="command-row">
      <input
        :value="command"
        type="text"
        autocomplete="off"
        spellcheck="false"
        aria-label="输入运营任务指令"
        :placeholder="`以${currentRole?.name || ''}身份输入任务，例如：${quickTasks[0]?.example || ''}`"
        @input="emit('update:command', $event.target.value)"
        @keydown.enter.prevent="emit('run')"
      />
      <button class="run-btn" :disabled="running" :aria-busy="running" @click="emit('run')">
        {{ running ? '正在生成方案…' : '运行任务' }}
      </button>
    </div>
    <div class="example-row">
      <span>快捷指令</span>
      <div class="chips">
        <button
          v-for="task in quickTasks"
          :key="task.id"
          class="chip"
          @click="emit('load-example', task)"
        >
          {{ task.name }}
        </button>
      </div>
    </div>
  </div>
</template>
