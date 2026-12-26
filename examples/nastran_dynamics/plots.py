"""Visualize only verified MSC results. All plotted positions are in SI units."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from .study import decay, grid, reference

INK, BLUE, RED, TEAL = "#142e47", "#1561ac", "#be481b", "#007c71"


def animation(path, modes):
    fig, axes = plt.subplots(2, 1, figsize=(10, 4.7), dpi=105)
    fig.subplots_adjust(top=.79, bottom=.08, hspace=.65)
    fig.text(.07, .90, "SOL 103    /    Axial eigenvectors", fontsize=17, weight="bold")
    fig.text(.07, .835, "max |T1| = 1     •     display amplitude 16% of spacing     •     one cycle per loop, time rescaled")
    frames = []
    for phase in np.arange(40)*2*np.pi/40:
        for index, (ax, (hz, mode)) in enumerate(zip(axes, modes), 1):
            ax.clear()
            ax.axis("off")
            ax.set(xlim=(-.15, 2.34), ylim=(-.38, .43))
            u = np.array([0., *mode])/max(abs(np.array(mode)))
            pos = np.arange(3)+.16*u*np.sin(phase)
            ax.text(-.12, .31, f"Mode {index}     {hz:.5f} Hz", weight="bold", fontsize=13)
            ax.plot([0, 0], [-.21, .21], lw=6, color=INK)
            for j, col in enumerate([BLUE, TEAL], 1):
                ax.axvline(j, .11, .75, color="#bdcbd7", ls="--")
                z = np.linspace(0, 1, 37)
                wave = np.zeros_like(z)
                wave[4:-4] = .055*np.sin(np.arange(29)*np.pi/2)
                ax.plot(pos[j-1]+z*(pos[j]-pos[j-1]), wave, color=INK, lw=1.6)
                ax.scatter(pos[j], 0, marker="s", s=970, color=col, zorder=3)
                ax.text(pos[j], 0, f"{j+1}", ha="center", va="center", color="white", weight="bold")
                ax.text(j, -.30, f"T1 = {u[j]:+.4f}", ha="center", color=col)
        fig.canvas.draw()
        frames.append(Image.fromarray(np.asarray(fig.canvas.buffer_rgba()).copy()).convert("RGB"))
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=50, loop=0)
    plt.close(fig)


def render(out, data, report):
    plt.rcParams.update({"text.color": INK, "axes.labelcolor": INK, "font.size": 11,
                         "axes.spines.top": False, "axes.spines.right": False})
    animation(out/"modes.gif", data["m103"])
    for freq, jobs, name in [(True, ("f108", "f111"), "sweep"),
                             (False, ("t109", "t112"), "impact")]:
        fig, (a, b) = plt.subplots(2, 1, figsize=(11, 6.8), sharex=True, layout="constrained")
        x = np.array(grid(jobs[0]))
        fig.suptitle("Node 3    /    " + ("Harmonic response to 10 N" if freq else
                     "Free decay after a 20 ms triangular pulse"), weight="bold", size=16)
        series = [("Theory", reference(x, freq)[:, 1], INK, "-")]
        for job, color, style in zip(jobs, [BLUE, RED], ["-", "o"]):
            y = np.array(data[job])[:, 1]
            series.append(("SOL "+job[1:], y, color, style))
            if freq:
                table = np.c_[x, y.real, y.imag, abs(y), np.angle(y, deg=True)]
                header = "Hz,real_m,imag_m,amplitude_m,phase_deg"
            else:
                table = np.c_[x, y]
                header = "time_s,u3x_m"
            np.savetxt(out/(job+".csv"), table, header=header, delimiter=",", comments="")
        for label, y, color, style in series:
            opts = dict(color=color, markevery=len(x)//76, ms=4, mfc="none",
                        lw=3 if label=="Theory" else 1.6, label=label)
            a.plot(x, 1000*(abs(y) if freq else y), style, **opts)
            if freq:
                b.plot(x, np.angle(y, deg=True), style, **opts)
        if freq:
            a.set(yscale="log", ylabel="Amplitude (mm)", ylim=(.1, 230))
            b.set(ylabel="Phase (deg)", xlabel="Frequency (Hz)")
            for peak in report["responses"]["f108"]["peaks"]:
                f, amp = peak["hz"], peak["amplitude_m"]*1000
                a.scatter(f, amp, color=TEAL, zorder=4)
                a.annotate(f"{f:.2f} Hz   {amp:.3f} mm", (f, amp), xytext=(6, 8),
                           textcoords="offset points", color=TEAL)
        else:
            a.set(ylabel="Displacement (mm)")
            direct = np.array(data["t109"])[:, 1]
            rate, offset = decay(x, direct)
            b.semilogy(x, np.maximum(abs(direct)*1000, .0001), color=BLUE, label="|SOL 109|")
            late = x >= .6
            b.semilogy(x[late], 1000*np.exp(offset-rate*x[late]), color=RED,
                       label=f"Late peak fit    {rate:.4f} /s", lw=2)
            b.set(ylabel="Magnitude (mm)", xlabel="Time (s)", ylim=(.01, 2.5))
            b.legend(ncol=2, loc="lower left")
            a.axvspan(0, .02, color=TEAL, alpha=.17)
        for ax in (a, b):
            ax.grid(alpha=.19)
            ax.set_xlim(x[0], x[-1])
        a.legend(ncol=3, loc="upper right")
        fig.savefig(out/(name+".png"), dpi=180)
        plt.close(fig)
