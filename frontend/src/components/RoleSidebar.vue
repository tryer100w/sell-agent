<script setup>
defineProps({
  roles: { type: Array, required: true },
  currentRoleId: { type: String, required: true },
  storeInfo: { type: Object, default: null },
  roleCount: { type: Number, default: 0 },
  taskCount: { type: Number, default: 0 },
});

const emit = defineEmits(['switch']);
</script>

<template>
  <aside class="sidebar" aria-label="店铺与运营身份">
    <div class="brand">
      <div class="brand-mark">拾</div>
      <div>
        <strong>拾光 OPS</strong>
        <span>AGENT CONSOLE</span>
      </div>
    </div>

    <div class="store-card">
      <span class="store-label">当前店铺</span>
      <strong>{{ storeInfo?.name || '加载中…' }}</strong>
      <span>{{ storeInfo?.platform }} · {{ storeInfo?.category }}</span>
      <div class="store-period">{{ storeInfo?.period || '—' }}</div>
    </div>

    <div class="nav-label"><span>运营身份</span><i>ROLE SWITCH</i></div>
    <nav class="role-list" aria-label="运营身份切换">
      <button
        v-for="role in roles"
        :key="role.id"
        :class="['role-item', `role-${role.id}`, { active: role.id === currentRoleId }]"
        @click="emit('switch', role.id)"
      >
        <span class="role-glyph">{{ role.glyph }}</span>
        <span class="role-meta">
          <strong>{{ role.name }}</strong>
          <small>{{ role.tagline }}</small>
        </span>
        <span class="role-arrow">›</span>
      </button>
    </nav>

    <div class="sidebar-foot">
      <div><strong>{{ roleCount }}</strong><span>运营身份</span></div>
      <div><strong>{{ taskCount }}</strong><span>可执行任务</span></div>
    </div>
  </aside>
</template>
