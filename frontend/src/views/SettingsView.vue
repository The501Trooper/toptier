<script setup>
import BackupCard from '../components/BackupCard.vue'
import MaintenanceCard from '../components/MaintenanceCard.vue'
</script>

<template>
  <div class="settings-view">
    <header>
      <h2>Settings</h2>
      <p class="subcopy">Backups and housekeeping.</p>
    </header>

    <BackupCard />
    <MaintenanceCard />
  </div>
</template>

<style scoped>
.settings-view {
  padding: 24px;
  max-width: 720px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

header h2 {
  font-family: var(--font-display);
  margin: 0 0 4px;
}

.subcopy {
  color: var(--text-muted);
  font-size: 13px;
  margin: 0;
}
</style>
