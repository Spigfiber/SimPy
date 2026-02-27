import simpy
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from scipy import stats
from dataclasses import dataclass, field
from typing import List

# fondo oscuro para todas las graficas
plt.style.use("dark_background")


# aqui guardamos los ajustes que el usuario elige al inicio
@dataclass
class Parametros:
    num_cajeros: int
    tiempo_simulacion: int
    media_llegadas: float = 5.0
    media_servicio: float = 4.0
    seed: int = 42


# aqui guardamos todo lo que va pasando durante la simulacion
@dataclass
class Resultados:
    tiempos_espera: List[float] = field(default_factory=list)
    longitudes_cola: List[int] = field(default_factory=list)
    tiempos: List[float] = field(default_factory=list)


# lo que hace cada cliente: llega, espera si hay fila, lo atienden y se va
def cliente(env, cajero, resultados: Resultados, params: Parametros):
    llegada = env.now

    with cajero.request() as request:
        # aqui el cliente se queda parado hasta que llegue su turno
        yield request

        # llego su turno, ve cuanto tiempo estuvo esperando
        espera = env.now - llegada
        resultados.tiempos_espera.append(espera)

        # el cajero lo atiende por un tiempo aleatorio
        tiempo_servicio = np.random.exponential(params.media_servicio)
        yield env.timeout(tiempo_servicio)


# cada cierto tiempo llega un cliente nuevo al banco
def llegada_clientes(env, cajero, resultados: Resultados, params: Parametros):
    while True:
        # espera un tiempo aleatorio hasta que llegue el siguiente
        inter_arrival = np.random.exponential(params.media_llegadas)
        yield env.timeout(inter_arrival)
        env.process(cliente(env, cajero, resultados, params))


# cada minuto toma cuanta gente hay haciendo fila en ese momento
def monitor(env, cajero, resultados: Resultados):
    while True:
        resultados.longitudes_cola.append(len(cajero.queue))
        resultados.tiempos.append(env.now)
        yield env.timeout(1)


# ejecuta la simulacion completa y devuelve los datos
def ejecutar_simulacion(params: Parametros) -> Resultados:
    np.random.seed(params.seed)
    resultados = Resultados()

    env = simpy.Environment()
    cajero = simpy.Resource(env, capacity=params.num_cajeros)

    env.process(llegada_clientes(env, cajero, resultados, params))
    env.process(monitor(env, cajero, resultados))
    env.run(until=params.tiempo_simulacion)

    return resultados


# calculamos los numeros importantes y se muestran en consola
def analizar_resultados(resultados: Resultados, params: Parametros):
    esperas = resultados.tiempos_espera

    # si nadie paso por el banco no hay nada que analizar
    if len(esperas) == 0:
        print("No se atendio ningun cliente durante la simulacion.")
        return None

    df = pd.DataFrame({"Espera": esperas})
    media    = df["Espera"].mean()
    varianza = df["Espera"].var()
    mediana  = df["Espera"].median()
    p95      = df["Espera"].quantile(0.95)
    error    = stats.sem(df["Espera"])
    ic       = stats.t.interval(0.95, len(df["Espera"]) - 1, loc=media, scale=error)

    # rho nos dice que tan ocupados estuvieron los cajeros en promedio
    rho = params.media_servicio / (params.media_llegadas * params.num_cajeros)

    print("\n" + "-" * 45)
    print("       RESULTADOS DE LA SIMULACION")
    print("-" * 45)
    print(f"  Clientes atendidos      : {len(df)}")
    print(f"  Tiempo promedio espera  : {media:.2f} min")
    print(f"  Mediana de espera       : {mediana:.2f} min")
    print(f"  Percentil 95 espera     : {p95:.2f} min")
    print(f"  Varianza                : {varianza:.2f}")
    print(f"  IC 95%                  : ({ic[0]:.2f}, {ic[1]:.2f})")
    print(f"  Cola maxima alcanzada   : {max(resultados.longitudes_cola)}")
    print("-" * 45)
    print(f"  Factor de utilizacion   : {rho:.2%}")
    if rho >= 1:
        print("  AVISO: el sistema esta sobrecargado, la fila no para de crecer")
    else:
        print("  Sistema estable, los cajeros dan abasto")
    print("-" * 45)

    return df


# grafico 1: como fue creciendo y bajando la cola minuto a minuto
def grafico_cola_animado(resultados: Resultados, params: Parametros):
    tiempos = resultados.tiempos
    colas   = resultados.longitudes_cola

    fig, ax = plt.subplots(figsize=(11, 5))
    fig.suptitle("Longitud de la cola a lo largo del tiempo", fontsize=13, color="white")

    # reducimos cuantos frames hay para que no tarde demasiado
    paso   = max(1, len(tiempos) // 300)
    frames = list(range(1, len(tiempos), paso))

    def actualizar(frame):
        ax.clear()
        ax.set_xlim(0, params.tiempo_simulacion)
        ax.set_ylim(0, max(colas) + 2)
        ax.set_xlabel("Tiempo (min)")
        ax.set_ylabel("Clientes en cola")

        # dibujamos la linea hasta donde vamos
        ax.plot(tiempos[:frame], colas[:frame], color="cyan", linewidth=2)
        ax.fill_between(tiempos[:frame], colas[:frame], color="cyan", alpha=0.12)

        # la media se recalcula con los datos que ya tenemos hasta aqui
        media_parcial = np.mean(colas[:frame])
        ax.axhline(
            media_parcial,
            color="yellow", linestyle="--", linewidth=1,
            label=f"Media actual: {media_parcial:.1f}"
        )
        ax.legend(loc="upper right", fontsize=9)

        # contador de tiempo en la esquina superior izquierda
        ax.text(
            0.02, 0.93,
            f"t = {tiempos[frame-1]:.0f} min   cola = {colas[frame-1]}",
            transform=ax.transAxes, fontsize=10, color="white",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#1a1a1a", alpha=0.8)
        )

    anim = FuncAnimation(fig, actualizar, frames=frames, interval=30, repeat=False)
    plt.tight_layout()
    plt.show()


# grafico 2: cuantos clientes esperaron cada rango de tiempo
def grafico_histograma_animado(df: pd.DataFrame):
    esperas = df["Espera"].values
    media   = esperas.mean()
    p95     = np.percentile(esperas, 95)

    # los bins los calculamos antes para que no salten durante la animacion
    bins   = np.linspace(0, esperas.max(), 26)
    counts, _ = np.histogram(esperas, bins=bins)

    fig, ax = plt.subplots(figsize=(9, 5))
    fig.suptitle("Distribucion del tiempo de espera", fontsize=13, color="white")

    # cada frame revela una barra mas de izquierda a derecha
    frames = list(range(1, len(counts) + 1))

    def actualizar(frame):
        ax.clear()
        ax.set_xlim(bins[0], bins[-1])
        ax.set_ylim(0, max(counts) * 1.2)
        ax.set_xlabel("Tiempo de espera (min)")
        ax.set_ylabel("Cantidad de clientes")

        # vamos mostrando solo las barras que ya llegaron
        for i in range(frame):
            ax.bar(
                bins[i], counts[i],
                width=(bins[1] - bins[0]) * 0.9,
                color="orange", edgecolor="white", alpha=0.85,
                align="edge"
            )

        # las lineas de referencia estan desde el principio
        ax.axvline(media, color="cyan",  linestyle="--", linewidth=1.5, label=f"Media: {media:.2f}")
        ax.axvline(p95,   color="red",   linestyle="--", linewidth=1.5, label=f"P95: {p95:.2f}")
        ax.legend(fontsize=9)

    anim = FuncAnimation(fig, actualizar, frames=frames, interval=60, repeat=False)
    plt.tight_layout()
    plt.show()


# grafico 3: boxplot que se construye de abajo hacia arriba
def grafico_boxplot_animado(df: pd.DataFrame):
    esperas = df["Espera"].values

    # calculamos los valores del boxplot de una vez antes de animar
    q1      = np.percentile(esperas, 25)
    q3      = np.percentile(esperas, 75)
    mediana = np.median(esperas)
    minimo  = esperas.min()
    maximo  = esperas.max()

    fig, ax = plt.subplots(figsize=(6, 7))
    fig.suptitle("Boxplot del tiempo de espera", fontsize=13, color="white")

    total_frames = 60

    def actualizar(frame):
        ax.clear()
        ax.set_xlim(0, 2)
        ax.set_ylim(minimo - 1, maximo + 1)
        ax.set_xticks([1])
        ax.set_xticklabels(["Espera (min)"])
        ax.set_ylabel("Tiempo (min)")

        # prog va de 0 a 1 y lo usamos para estirar cada parte del grafico
        prog = frame / total_frames

        # inferior crece hacia arriba hasta llegar al cuartil 1
        bigote_inf_top = minimo + (q1 - minimo) * prog
        ax.plot([1, 1], [minimo, bigote_inf_top], color="white", linewidth=2)

        # la caja se va estirando desde q1 hasta q3
        altura_caja = (q3 - q1) * prog
        rect = plt.Rectangle(
            (0.6, q1), 0.8, altura_caja,
            facecolor="#ff8c00", edgecolor="white", linewidth=1.5
        )
        ax.add_patch(rect)

        # la linea de la mediana aparece cuando ya va a la mitad
        if prog > 0.5:
            ax.plot([0.6, 1.4], [mediana, mediana], color="cyan", linewidth=2.5)

        # superior crece hacia arriba hasta el maximo
        bigote_sup_top = q3 + (maximo - q3) * prog
        ax.plot([1, 1], [q3, bigote_sup_top], color="white", linewidth=2)

        # etiquetas con los valores para que quede claro que es cada parte
        ax.text(1.5, mediana, f"Mediana: {mediana:.2f}", color="cyan",  fontsize=9, va="center")
        ax.text(1.5, q1,      f"Q1: {q1:.2f}",           color="white", fontsize=8, va="center")
        ax.text(1.5, q3,      f"Q3: {q3:.2f}",           color="white", fontsize=8, va="center")

    anim = FuncAnimation(fig, actualizar, frames=total_frames, interval=40, repeat=False)
    plt.tight_layout()
    plt.show()


# pregunta al usuario cual grafico quiere, lo muestra, y pregunta si quiere otro
def mostrar_graficos(resultados: Resultados, df: pd.DataFrame, params: Parametros):

    # cada opcion tiene un nombre y la funcion que la dibuja
    opciones = {
        "1": ("Cola en el tiempo",       lambda: grafico_cola_animado(resultados, params)),
        "2": ("Histograma de esperas",   lambda: grafico_histograma_animado(df)),
        "3": ("Boxplot de esperas",      lambda: grafico_boxplot_animado(df)),
    }

    while True:
        print("\nQue grafico deseas ver?")
        for clave, (nombre, _) in opciones.items():
            print(f"  {clave} - {nombre}")
        print("  0 - Salir")

        eleccion = input("Elige una opcion: ").strip()

        if eleccion == "0":
            print("Hasta luego.")
            break
        elif eleccion in opciones:
            nombre, funcion = opciones[eleccion]
            print(f"\nMostrando: {nombre}")
            funcion()
        else:
            print("Opcion no valida, intenta de nuevo.")


# le pedimos los datos al usuario con validacion 
def pedir_parametros() -> Parametros:
    print("\n" + "-" * 40)
    print("   SIMULACION INTERACTIVA - BANCO")
    print("-" * 40)

    # pide un entero y repite hasta que el usuario escriba algo valido
    def pedir_int(mensaje, minimo=1):
        while True:
            try:
                val = int(input(mensaje))
                if val < minimo:
                    print(f"  Tiene que ser mayor o igual a {minimo}")
                else:
                    return val
            except ValueError:
                print("  Eso no es un numero entero, intentalo de nuevo.")

    # Para numeros con decimales
    def pedir_float(mensaje, minimo=0.1):
        while True:
            try:
                val = float(input(mensaje))
                if val < minimo:
                    print(f"  Tiene que ser mayor a {minimo}")
                else:
                    return val
            except ValueError:
                print("  Eso no es un numero valido, intentalo de nuevo.")

    num_cajeros    = pedir_int("Numero de cajeros (ej. 2): ")
    tiempo_sim     = pedir_int("Tiempo de simulacion en minutos (ej. 240): ", minimo=10)
    media_llegadas = pedir_float("Minutos promedio entre llegadas (ej. 5.0): ")
    media_servicio = pedir_float("Minutos promedio de atencion por cliente (ej. 4.0): ")
    seed           = pedir_int("Semilla aleatoria, cualquier numero (ej. 42): ", minimo=0)

    return Parametros(
        num_cajeros=num_cajeros,
        tiempo_simulacion=tiempo_sim,
        media_llegadas=media_llegadas,
        media_servicio=media_servicio,
        seed=seed
    )


# ejecucion principal: pedimos parametros, corremos la simulacion, analizamos resultados y mostramos graficos
if __name__ == "__main__":
    params = pedir_parametros()

    print("\nEjecutando simulacion, un momento...")
    resultados = ejecutar_simulacion(params)

    df = analizar_resultados(resultados, params)

    if df is not None:
        mostrar_graficos(resultados, df, params)