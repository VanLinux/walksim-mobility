"""Mapas de ocupación por zona y densidades calculadas de trayectorias SUMO."""

from matplotlib.cm import ScalarMappable
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from walksim.analysis.plot_style import use_plot_font

DENSITY_SCALE = LinearSegmentedColormap.from_list(
    "walksim_density", ("#252B41", "#335986", "#337E9B", "#55ADAE", "#C7EFE7")
)


def _axes(figure, dark):
    figure.clear()
    bg, ink = ("#292B2F", "#F0F1F2") if dark else ("#FFFFFF", "#30343B")
    figure.set_facecolor(bg)
    ax = figure.subplots()
    ax.set_facecolor(bg)
    ax.tick_params(colors=ink)
    for spine in ax.spines.values():
        spine.set_color(ink)
    figure.subplots_adjust(left=0.14, right=0.86, top=0.87, bottom=0.18)
    return ax, ink


def _message(ax, ink, text):
    ax.text(0.5, 0.5, text, ha="center", va="center", transform=ax.transAxes, color=ink)
    ax.set_axis_off()


@use_plot_font
def draw_terminal(figure, view, result=None, dark=False):
    ax, ink = _axes(figure, dark)
    if result is None:
        _message(ax, ink, "Calcula o simula para mostrar esta vista")
        return
    if view == "queue":
        rows = result["series"]
        t = [row["time_s"] / 60 for row in rows]
        t.append((rows[-1]["time_s"] + rows[-1]["interval_s"]) / 60)
        y = [row["mean_queue"] for row in rows]
        ax.step(t, [*y, y[-1]], where="post", color="#337F99" if not dark else "#83CEE6", lw=2)
        ax.set(xlim=(0, t[-1]), ylim=(0, max(1, max(y) * 1.1)))
        ax.set_title("Taquillas · evolución de la fila", color=ink)
        ax.set_xlabel("Tiempo de observación (min)", color=ink)
        ax.set_ylabel("Personas en fila · media del intervalo", color=ink)
        ax.grid(color=ink, alpha=0.18)
        return

    cmap = DENSITY_SCALE
    if view == "zones":
        rows = result["rows"]
        scale = Normalize(0, max(0.01, result["max_density"]))
        offset = 0
        for i, row in enumerate(rows, 1):
            length, width = row["length_m"], row["width_m"]
            ax.add_patch(
                Rectangle(
                    (offset, 0),
                    length,
                    width,
                    facecolor=cmap(scale(row["density"])),
                    edgecolor=ink,
                    linewidth=0.8,
                )
            )
            ax.text(
                offset + length / 2,
                0.5 * width,
                str(i),
                color="#171717" if scale(row["density"]) > 0.65 else "white",
                ha="center",
                va="center",
            )
            offset += length + 0.5
        ax.set_xlim(0, offset)
        ax.set_ylim(0, max(r["width_m"] for r in rows) * 1.05)
        ax.set_title("Ocupación por zona · esquema, sin posiciones observadas", color=ink)
    else:
        x, cells = result["inputs"], result["cells"]
        density = "max_density" if view == "peak" else "mean_density"
        scale = Normalize(0, max(0.01, max(cell[density] for cell in cells)))
        for c in cells:
            ax.add_patch(
                Rectangle(
                    (c["x_m"], c["y_m"]),
                    c["width_m"],
                    c["height_m"],
                    facecolor=cmap(scale(c[density])),
                    linewidth=0,
                )
            )
        half_l, half_w = x["length_m"] / 2, x["height_m"] / 2
        ax.set_xlim(-half_l, half_l)
        ax.set_ylim(-half_w, half_w)
        ax.set_title(
            "SUMO · máximo local de cada celda"
            if view == "peak"
            else "SUMO · densidad media de cada celda",
            color=ink,
        )
        ax.set_xlabel("Oeste — Este (m)", color=ink)
        ax.set_ylabel("Sur — Norte (m)", color=ink)
    ax.set_aspect("equal", adjustable="box")
    bar = figure.colorbar(ScalarMappable(norm=scale, cmap=cmap), ax=ax, shrink=0.84, pad=0.03)
    bar.set_label("Personas/m²", color=ink)
    bar.ax.tick_params(colors=ink)
    if view == "zones":
        ax.set_axis_off()


def report_plot(view, result):
    figure = Figure(figsize=(9, 4.8), dpi=120)
    draw_terminal(figure, view, result)
    return figure
