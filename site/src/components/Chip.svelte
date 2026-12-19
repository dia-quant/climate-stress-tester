<script lang="ts">
  // Status pill: a colour and always a text label (never colour alone).
  let { status, label }: { status: string; label: string } = $props();
</script>

<span class="chip s-{status}">{label}</span>

<style>
  .chip {
    display: inline-flex;
    align-items: center;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: var(--t-xs);
    font-weight: 600;
    white-space: nowrap;
    border: 1px solid transparent;
  }
  .s-critical {
    background: rgba(255, 122, 107, 0.16);
    color: #ffb2a8;
    border-color: rgba(255, 122, 107, 0.4);
  }
  .s-warning {
    background: rgba(244, 178, 106, 0.15);
    color: #f7cd98;
    border-color: rgba(244, 178, 106, 0.4);
  }
  .s-info {
    background: rgba(145, 152, 165, 0.12);
    color: #c6ccd6;
    border-color: rgba(145, 152, 165, 0.3);
  }
  .s-ok {
    background: rgba(143, 214, 148, 0.12);
    color: #a9e2ad;
    border-color: rgba(143, 214, 148, 0.3);
  }
</style>
