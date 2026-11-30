import sys

# datos de la consigna (memoria en K)
MEM_SO = 100            
MEM_USUARIO = 450        
MAX_PROCESOS = 10       
NIVEL_MULTIPROG = 5     
NUEVO = "Nuevo"
LISTO = "Listo"
LISTO_SUSP = "Listo y Suspendido"
EJECUCION = "Ejecución"
TERMINADO = "Terminado"

# cada proceso que se carga
class Proceso:
    def __init__(self, pid, tam, arribo, irrupcion):
        self.pid = pid
        self.tam = tam
        self.arribo = arribo
        self.irrupcion = irrupcion       
        # lo que le falta ejecutar, se usa para srtf
        self.restante = irrupcion        
        self.estado = None               
        self.fin = None
        self.particion = None            

    # retorno = fin - arribo, espera = retorno - irrupcion
    @property
    def retorno(self):
        return self.fin - self.arribo

    @property
    def espera(self):
        return self.retorno - self.irrupcion


# un pedazo de memoria, si pid es None esta libre
class Particion:
    def __init__(self, idp, inicio, tam, pid=None):
        self.id = idp
        self.inicio = inicio
        self.tam = tam
        self.pid = pid                   

    @property
    def libre(self):
        return self.pid is None


# memoria de usuario con particiones variables
class Memoria:

    def __init__(self):
        # al principio hay un solo hueco con los 450K
        self.contador = 1
        self.particiones = [Particion(self.contador, MEM_SO, MEM_USUARIO)]

    # best fit: busca el hueco libre mas chico donde entre el proceso
    def best_fit(self, tam):
        mejor = None
        for p in self.particiones:
            if p.libre and p.tam >= tam:
                if mejor is None or p.tam < mejor.tam:
                    mejor = p
        return mejor

    def asignar(self, proceso):
        hueco = self.best_fit(proceso.tam)
        if hueco is None:
            return False
        # si entra justo se usa el hueco entero
        if hueco.tam == proceso.tam:
            hueco.pid = proceso.pid
            proceso.particion = hueco.id
        else:
            
            # si sobra lugar se corta el hueco: adelante va el proceso y lo que queda sigue libre
            self.contador += 1
            nueva = Particion(self.contador, hueco.inicio, proceso.tam, proceso.pid)
            hueco.inicio += proceso.tam
            hueco.tam -= proceso.tam
            self.particiones.insert(self.particiones.index(hueco), nueva)
            proceso.particion = nueva.id
        return True

    # cuando termina un proceso se libera su particion y se juntan los huecos
    def liberar(self, proceso):
        for p in self.particiones:
            if p.pid == proceso.pid:
                p.pid = None
                break
        proceso.particion = None
        self._unir_libres()

    # junta los huecos libres que esten pegados
    def _unir_libres(self):
        i = 0
        while i < len(self.particiones) - 1:
            a, b = self.particiones[i], self.particiones[i + 1]
            if a.libre and b.libre:
                a.tam += b.tam
                del self.particiones[i + 1]
            else:
                i += 1

    # en mvt la particion es del tamaño justo del proceso, asi que siempre da 0
    def fragmentacion_interna(self, _particion):
        return 0



# aca esta toda la logica de la simulacion
class Simulador:
    def __init__(self, procesos):
        # se ordenan por arribo para ir procesandolos en orden
        self.procesos = sorted(procesos, key=lambda p: (p.arribo, p.pid))
        self.mem = Memoria()
        self.t = 0
        self.cpu = None                 
        self.listos = []                 
        self.susp = []                   
        self.nuevos = []                 
        self.terminados = []
        self.eventos = []                

    
    # cuenta los que estan en ejecucion, listos y listos/suspendidos (maximo 5)
    def en_sistema(self):
        return (1 if self.cpu else 0) + len(self.listos) + len(self.susp)

    # guarda lo que paso para mostrarlo en la pantalla del evento
    def log(self, msg):
        self.eventos.append(msg)

  
    # pasa a nuevo los procesos que ya llegaron
    def procesar_llegadas(self):
        for p in self.procesos:
            if p.estado is None and p.arribo <= self.t:
                p.estado = NUEVO
                self.nuevos.append(p)
                self.log(f"Llega el proceso {p.pid} (tam {p.tam}K, "
                         f"irrupción {p.irrupcion}) -> {NUEVO}")

    # si se libero memoria se suben los suspendidos a listos
    def cargar_suspendidos(self):
        for p in list(self.susp):
            if self.mem.asignar(p):
                self.susp.remove(p)
                p.estado = LISTO
                self.listos.append(p)
                self.log(f"Proceso {p.pid}: {LISTO_SUSP} -> {LISTO} "
                         f"(partición {p.particion})")

    # admite nuevos mientras no se pase el nivel de multiprogramacion
    # si no hay lugar en memoria quedan como listos y suspendidos
    def admitir_nuevos(self):
        while self.nuevos and self.en_sistema() < NIVEL_MULTIPROG:
            p = self.nuevos.pop(0)
            if self.mem.asignar(p):
                p.estado = LISTO
                self.listos.append(p)
                self.log(f"Proceso {p.pid} admitido: {NUEVO} -> {LISTO} "
                         f"(Best-Fit, partición {p.particion})")
            else:
                p.estado = LISTO_SUSP
                self.susp.append(p)
                self.log(f"Proceso {p.pid} admitido: {NUEVO} -> {LISTO_SUSP} "
                         f"(no hay hueco en memoria)")
        # los que no pudieron entrar se quedan en nuevo
        for p in self.nuevos:
            self.log(f"Proceso {p.pid} espera en {NUEVO} "
                     f"(nivel de multiprogramación = {NIVEL_MULTIPROG} alcanzado)")

    # srtf: se elige el que tenga menos tiempo restante
    def planificar(self):
        if not self.listos:
            return
        # si empatan va el que llego primero
        mejor = min(self.listos, key=lambda p: (p.restante, p.arribo, p.pid))
        if self.cpu is None:
            self.listos.remove(mejor)
            self.cpu = mejor
            mejor.estado = EJECUCION
            self.log(f"Proceso {mejor.pid}: {LISTO} -> {EJECUCION}")
        # si llega uno mas corto que el que esta ejecutando, lo saca (expropiacion)
        elif mejor.restante < self.cpu.restante:
            actual = self.cpu
            actual.estado = LISTO
            self.listos.append(actual)
            self.listos.remove(mejor)
            self.cpu = mejor
            mejor.estado = EJECUCION
            self.log(f"Expropiación (SRTF): sale {actual.pid} "
                     f"(restante {actual.restante}), entra {mejor.pid} "
                     f"(restante {mejor.restante})")

    # termina el proceso que esta en cpu y libera su memoria
    def terminar_cpu(self):
        p = self.cpu
        p.restante = 0
        p.fin = self.t
        p.estado = TERMINADO
        self.mem.liberar(p)
        self.terminados.append(p)
        self.cpu = None
        self.log(f"Termina el proceso {p.pid} en t={self.t} "
                 f"(memoria liberada) -> {TERMINADO}")

    
    # muestra todo el estado en el instante actual
    def mostrar_estado(self):
        print("\n" + "=" * 72)
        print(f" INSTANTE t = {self.t}")
        print("=" * 72)
        for e in self.eventos:
            print(f"  * {e}")

        print("\n-- Procesador --")
        if self.cpu:
            print(f"  Ejecutando: proceso {self.cpu.pid} "
                  f"(restante {self.cpu.restante} de {self.cpu.irrupcion})")
        else:
            print("  Ocioso (ningún proceso en ejecución)")

        print("\n-- Tabla de particiones (memoria de usuario) --")
        print(f"  {'Id':>3} {'Inicio':>7} {'Tamaño':>7} {'Proceso':>8} {'Frag.int':>9}")
        print(f"  {'SO':>3} {0:>7} {MEM_SO:>7} {'-':>8} {'-':>9}")
        for p in self.mem.particiones:
            pid = p.pid if not p.libre else "libre"
            print(f"  {p.id:>3} {p.inicio:>7} {p.tam:>7} {str(pid):>8} "
                  f"{self.mem.fragmentacion_interna(p):>9}")

        print("\n-- Colas --")
        ls = sorted(self.listos, key=lambda p: (p.restante, p.arribo, p.pid))
        print("  Listos (en memoria, orden SRTF): " +
              (", ".join(f"P{p.pid}(rest {p.restante})" for p in ls) or "vacía"))
        print("  Listos y Suspendidos: " +
              (", ".join(f"P{p.pid}(rest {p.restante}, {p.tam}K)" for p in self.susp) or "vacía"))
        print("  Nuevos (esperando admisión): " +
              (", ".join(f"P{p.pid}" for p in self.nuevos) or "vacía"))
        print(f"  Multiprogramación: {self.en_sistema()}/{NIVEL_MULTIPROG}")
        print("  Terminados: " +
              (", ".join(f"P{p.pid}" for p in self.terminados) or "ninguno"))

    # para que no corra todo de una, espera un enter en cada evento
    def pausa(self):
        input("\n  [ENTER para continuar con el siguiente evento] ")

    # tiempos de retorno y espera, promedios y rendimiento
    def informe_final(self):
        print("\n" + "=" * 72)
        print(" INFORME ESTADÍSTICO FINAL")
        print("=" * 72)
        print(f"  {'Proceso':>8} {'Arribo':>7} {'Irrup.':>7} {'Fin':>5} "
              f"{'Retorno':>8} {'Espera':>7}")
        for p in sorted(self.procesos, key=lambda x: x.pid):
            print(f"  {p.pid:>8} {p.arribo:>7} {p.irrupcion:>7} {p.fin:>5} "
                  f"{p.retorno:>8} {p.espera:>7}")
        n = len(self.procesos)
        prom_ret = sum(p.retorno for p in self.procesos) / n
        prom_esp = sum(p.espera for p in self.procesos) / n
        print(f"\n  Tiempo de retorno promedio: {prom_ret:.2f}")
        print(f"  Tiempo de espera promedio:  {prom_esp:.2f}")
        total = max(p.fin for p in self.procesos)
        print(f"  Tiempo total de simulación: {total}")
        print(f"  Rendimiento del sistema: {n} trabajos / {total} u.t. = "
              f"{n / total:.4f} trabajos por unidad de tiempo")

    
    # bucle principal, avanza de evento en evento (llegada o fin de un proceso)
    def correr(self):
        self.t = min(p.arribo for p in self.procesos)
        while len(self.terminados) < len(self.procesos):
            
            self.procesar_llegadas()
            self.cargar_suspendidos()
            self.admitir_nuevos_sin_repetir()
            self.planificar()

            if self.hubo_evento:
                self.mostrar_estado()
                self.pausa()
            self.eventos = []
            self.hubo_evento = False

          
            # se busca cual es el proximo evento
            futuras = [p.arribo for p in self.procesos if p.estado is None]
            prox_llegada = min(futuras) if futuras else None
            if self.cpu:
                fin_cpu = self.t + self.cpu.restante
                # si llega alguien antes de que termine el que esta en cpu, se avanza hasta esa llegada
                if prox_llegada is not None and prox_llegada < fin_cpu:
                    dt = prox_llegada - self.t
                    self.cpu.restante -= dt
                    self.t = prox_llegada
                    self.hubo_evento = True     
                else:
                    # si no, se avanza hasta que termina el que esta ejecutando
                    self.t = fin_cpu
                    self.terminar_cpu()
                    self.hubo_evento = True     
            elif prox_llegada is not None:
                self.t = prox_llegada
                self.hubo_evento = True
            else:
                break
        # para que tambien se muestre cuando termina el ultimo
        if self.hubo_evento:
            self.mostrar_estado()
            self.pausa()
        self.informe_final()

    
    hubo_evento = True

    def admitir_nuevos_sin_repetir(self):
       
        self.admitir_nuevos()


# controla que los datos del proceso sean validos
def validar(pid, tam, arribo, irr, existentes):
    # el id no puede ser negativo
    if pid < 0:
        return "El id no puede ser negativo."
    if any(p.pid == pid for p in existentes):
        return f"El id {pid} ya existe."
    if len(existentes) >= MAX_PROCESOS:
        return (f"LÍMITE: ya hay {MAX_PROCESOS} procesos cargados (máximo permitido). "
                f"El proceso {pid} no se carga.")
    # si es mas grande que la memoria de usuario no entraria nunca
    if tam > MEM_USUARIO:
        return (f"RECHAZADO: el proceso {pid} pide {tam}K y supera los {MEM_USUARIO}K de "
                f"memoria de usuario. No entraría nunca en memoria, por eso no se carga.")
    if tam <= 0:
        return "El tamaño debe ser mayor que 0."
    if arribo < 0:
        return "El tiempo de arribo no puede ser negativo."
    if irr <= 0:
        return "El tiempo de irrupción debe ser mayor que 0."
    return None


# lee el archivo, una linea por proceso: id,tamaño,arribo,irrupcion
def cargar_archivo(ruta):
    procesos = []
    rechazados = 0
    # por si la ruta viene con comillas (pasa al arrastrar el archivo)
    ruta = ruta.strip().strip('"').strip("'")   
    with open(ruta, encoding="utf-8-sig", errors="replace") as f:
        for n, linea in enumerate(f, 1):
            # lo que este despues de # no se lee
            linea = linea.split("#")[0].strip()
            if not linea:
                continue
            # acepta separados por coma, punto y coma, tab o espacios
            campos = linea.replace(";", ",").replace("\t", ",").split(",")
            if len(campos) == 1:
                campos = linea.split()
            try:
                pid, tam, arribo, irr = [int(c.strip()) for c in campos]
            except ValueError:
                # si la primera linea es el encabezado se saltea
                if n == 1:               
                    continue
                print(f"  Línea {n} ignorada (formato inválido): {linea}")
                continue
            err = validar(pid, tam, arribo, irr, procesos)
            if err:
                print(f"  Línea {n} ignorada: {err}")
                rechazados += 1
                continue
            procesos.append(Proceso(pid, tam, arribo, irr))
    if rechazados:
        print(f"  >> {rechazados} línea(s) del archivo no se cargaron (ver avisos de arriba).")
    return procesos


# carga de procesos a mano por teclado
def cargar_manual(procesos):
    print("\n  Cargar procesos (escribí 'fin' o dejá el Id vacío para volver al menú)")
    while True:
        if len(procesos) >= MAX_PROCESOS:
            print(f"  Se alcanzó el máximo de {MAX_PROCESOS} procesos. No se pueden cargar más.")
            break
        try:
            s = input(f"\n  Proceso {len(procesos) + 1} - Id (ENTER o 'fin' para terminar): ").strip()
            if not s or s.lower() in ("fin", "f", "salir", "n"):
                break
            pid = int(s)
            tam = int(input("  Tamaño (K): "))
            arribo = int(input("  Tiempo de arribo: "))
            irr = int(input("  Tiempo de irrupción: "))
        except ValueError:
            print("  Valor inválido, se esperaba un número entero.")
            continue
        err = validar(pid, tam, arribo, irr, procesos)
        if err:
            print(f"  {err}")
            continue
        procesos.append(Proceso(pid, tam, arribo, irr))
        print(f"  Proceso {pid} cargado ({len(procesos)}/{MAX_PROCESOS}).")
        if len(procesos) < MAX_PROCESOS:
            otro = input("  ¿Cargar otro proceso? (s/n): ").strip().lower()
            if otro not in ("s", "si", "sí", ""):
                break
    print(f"  Carga manual terminada. Total de procesos cargados: {len(procesos)}.")
    return procesos


def listar(procesos):
    if not procesos:
        print("  (no hay procesos cargados)")
        return
    print(f"  {'Id':>4} {'Tamaño':>7} {'Arribo':>7} {'Irrup.':>7}")
    for p in procesos:
        print(f"  {p.pid:>4} {p.tam:>7} {p.arribo:>7} {p.irrupcion:>7}")


# para poder simular de nuevo sin perder los procesos cargados
def copia(procesos):
    return [Proceso(p.pid, p.tam, p.arribo, p.irrupcion) for p in procesos]



# menu principal
def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    procesos = []

    # si se arrastro un archivo sobre el exe se carga directo
    if args:
        try:
            procesos = cargar_archivo(args[0])
            print(f"Se cargaron {len(procesos)} procesos desde {args[0]}.")
        except OSError as e:
            print(f"No se pudo abrir el archivo: {e}")

    while True:
        print("\n===== SIMULADOR DE MEMORIA Y PLANIFICACIÓN =====")
        print(" 1) Cargar procesos desde archivo")
        print(" 2) Cargar procesos manualmente")
        print(" 3) Ver procesos cargados")
        print(" 4) Borrar todos los procesos")
        print(" 5) Ejecutar simulación")
        print(" 0) Salir")
        op = input(" Opción: ").strip()
        if op == "1":
            ruta = input("  Ruta del archivo: ").strip()
            try:
                procesos = cargar_archivo(ruta)
                print(f"  Se cargaron {len(procesos)} procesos.")
            except OSError as e:
                print(f"  No se pudo abrir el archivo: {e}")
        elif op == "2":
            procesos = cargar_manual(procesos)
        elif op == "3":
            listar(procesos)
        elif op == "4":
            procesos = []
            print("  Procesos borrados.")
        elif op == "5":
            if not procesos:
                print("  Primero hay que cargar procesos.")
                continue
            Simulador(copia(procesos)).correr()
        elif op == "0":
            break
        # si escribe cualquier otra cosa se avisa
        else:
            print("  Opción inválida, elegí una opción del menú (0 a 5).")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nPrograma interrumpido por el usuario.")