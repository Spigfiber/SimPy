# Simulacion de Cola en un Banco

Simulacion de una fila de banco usando SimPy. El usuario configura el numero de cajeros, el tiempo de simulacion y las tasas de llegada y atencion. Al terminar muestra estadisticas y graficos animados.

---

## Requisitos

Python 3.8 o superior y las siguientes librerias:

```
pip install simpy numpy pandas matplotlib scipy
```

---

## Como usarlo

```
python simulacion_banco.py
```

El programa te va a pedir estos datos al inicio:

- Numero de cajeros
- Tiempo total de simulacion (minutos)
- Promedio de minutos entre llegadas de clientes
- Promedio de minutos que tarda cada atencion
- Semilla aleatoria (para poder reproducir los mismos resultados)

---

## Que muestra

Al terminar la simulacion imprime en consola:

- Total de clientes atendidos
- Tiempo promedio, mediana y percentil 95 de espera
- Varianza e intervalo de confianza al 95%
- Cola maxima registrada
- Factor de utilizacion de los cajeros (rho)

Luego puedes elegir que graficos ver, uno por uno:

1. **Cola en el tiempo** - como fue cambiando la fila minuto a minuto
2. **Histograma de esperas** - cuantos clientes esperaron cada rango de tiempo
3. **Boxplot de esperas** - resumen estadistico visual de los tiempos de espera

Todos los graficos se construyen con animacion mientras los ves.

---

## Estructura del proyecto

```
simulacion_banco.py   -- codigo principal
README.md             -- este archivo
```

---

## Como se usa SimPy en este proyecto

SimPy simula el paso del tiempo sin que el programa tenga que esperar en tiempo real. Todo corre instantaneamente y SimPy se encarga de ordenar los eventos.

Hay tres conceptos clave:

**Environment** — es el reloj de la simulacion. Controla en que momento ocurre cada cosa.
```python
env = simpy.Environment()
env.run(until=tiempo_simulacion)
```

**Resource** — representa los cajeros. Cuando un cliente pide un cajero con `.request()`, SimPy lo pone en espera si todos estan ocupados y lo libera automaticamente cuando termina el `with`.
```python
cajero = simpy.Resource(env, capacity=num_cajeros)

with cajero.request() as request:
    yield request  # espera hasta que haya un cajero libre
```

**Process** — es cualquier funcion que usa `yield env.timeout(t)` para decirle a SimPy "aqui pasa el tiempo". En este proyecto hay tres procesos corriendo en paralelo: el generador de clientes, la atencion de cada cliente y el monitor de la cola.
```python
env.process(llegada_clientes(...))
env.process(monitor(...))
```

Cada vez que un proceso hace `yield`, SimPy avanza el reloj al siguiente evento pendiente y reactiva el proceso cuando le toca.

---

## Modelo utilizado

La simulacion sigue un modelo de colas **M/M/c**:

- Llegadas con distribucion exponencial
- Tiempos de servicio con distribucion exponencial
- `c` cajeros en paralelo (configurable)

Si el factor de utilizacion es mayor o igual a 1, el programa avisa que el sistema esta sobrecargado y la fila no converge.
