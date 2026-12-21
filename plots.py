import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns


def report(df, source, out):
    sns.set_theme(style="whitegrid")
    fig, axes = plt.subplots(3, 1, figsize=(10, 8), layout="constrained")
    rid = df.run_id.iloc[-1]
    g = df[df.run_id == rid]
    sec = (g.timestamp - g.timestamp.iloc[0]).dt.total_seconds()
    fig.suptitle(f"SentinelAI  /  {source} readings", fontsize=17, fontweight="bold")
    axes[0].plot(sec, g.cpu_pct, color="#00796b", marker=".", label="CPU")
    axes[0].plot(sec, g.mem_pct, color="#3e549c", marker=".", label="Memory")
    axes[0].set(title=f"Host utilization • latest session {str(rid)[:20]}", ylabel="Usage (%)", ylim=(0,100))
    axes[0].legend(loc="upper right", ncol=2)
    ax = axes[1]
    ax.plot(sec, g.latency_ms, color="#637894", linewidth=1)
    colors = {"UP":"#00796b", "SLOW":"#d18413", "ERROR":"#b54447", "DOWN":"#483356"}
    for status, color in colors.items():
        mask = g.status == status
        if mask.any():
            if status == "DOWN":
                ax.scatter(sec[mask], [0.04]*mask.sum(), transform=ax.get_xaxis_transform(),
                           color=color, marker="x", label="DOWN (no response)")
            else:
                ax.scatter(sec[mask], g.latency_ms[mask], color=color, s=15, label=status)
    ax.set(title="Service response • latest session", xlabel="Seconds from session start", ylabel="Latency (ms)")
    ax.legend(loc="upper left", bbox_to_anchor=(1,1), fontsize=9)
    counts = df.status.value_counts().reindex(colors, fill_value=0)
    bars = axes[2].barh(list(colors), counts, color=list(colors.values()))
    axes[2].bar_label(bars, padding=4)
    axes[2].set(title="Health checks across all sessions", xlabel="Number of readings", xlim=(0, counts.max()*1.2))
    fig.savefig(out / "overview.png", dpi=135)
    plt.close(fig)
