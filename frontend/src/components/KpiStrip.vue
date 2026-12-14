<script setup>
defineProps({
  kpis: { type: Array, required: true },
});
</script>

<template>
  <section class="kpi-grid" aria-label="角色关键指标">
    <div v-for="(kpi, index) in kpis" :key="kpi.label" class="kpi-card" :style="{ animationDelay: `${index * 70}ms` }">
      <span class="kpi-label">{{ kpi.label }}</span>
      <strong class="kpi-value">{{ kpi.value }}</strong>
      <span class="kpi-delta" :class="kpi.tone">{{ kpi.delta }}</span>
    </div>
  </section>
</template>
