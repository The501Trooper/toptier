<script setup>
// Shown on Matchup and Leaderboard when the account has no collections at
// all. Both views fetch per-collection, so with none selected they have
// nothing to request and would otherwise render an empty region — a dead end
// for a brand-new account.
defineOptions({ name: 'NoCollectionsNotice' })
</script>

<template>
  <div class="no-collections">
    <h3>No collections yet</h3>
    <p>A collection holds the titles you want to rank. Create one, then import or add titles to it.</p>
    <RouterLink :to="{ name: 'collections' }" class="cta">Create a collection</RouterLink>
  </div>
</template>

<style scoped>
.no-collections {
  max-width: 420px;
  margin: 48px auto;
  text-align: center;
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-card);
  padding: 28px 24px;
}

.no-collections h3 {
  font-family: var(--font-display);
  font-size: 15px;
  margin: 0 0 8px;
}

.no-collections p {
  color: var(--text-muted);
  font-size: 13px;
  margin: 0 0 18px;
}

.cta {
  display: inline-block;
  background: var(--accent);
  color: var(--text-on-accent);
  font-weight: 600;
  font-size: 12.5px;
  padding: 8px 14px;
  border-radius: 9px;
  text-decoration: none;
}
</style>
