import can
import cantools
import time
import threading
import os

# 1. Carrega o contrato da rede
db = cantools.database.load_file('network_v1.dbc')
bus = can.interface.Bus(interface='udp_multicast', channel='224.0.0.1')

# ==========================================
# RTOS: MEMÓRIA COMPARTILHADA (ESTADO DO PAINEL)
# ==========================================
class DashboardState:
    def __init__(self):
        self.lock = threading.Lock()
        self.gear = 0
        self.rpm = 0
        self.speed = 0.0

state = DashboardState()

def clear_screen():
    """Limpa o terminal de acordo com o Sistema Operacional."""
    os.system('cls' if os.name == 'nt' else 'clear')

# ==========================================
# RTOS: TASK DE RECEPÇÃO (Rx - Escuta Contínua)
# ==========================================
def task_rx_network():
    """Escuta todas as mensagens da rede e filtra as de interesse."""
    while True:
        msg = bus.recv(timeout=1.0)
        if msg:
            try:
                # Decodifica usando o DBC
                decoded = db.decode_message(msg.arbitration_id, msg.data)
                
                # Adquire o Mutex e atualiza apenas a variável correspondente
                with state.lock:
                    if msg.arbitration_id == 0x100:   # GEARBOX_STATUS
                        state.gear = decoded['Current_Gear']
                    elif msg.arbitration_id == 0x200: # ENGINE_STATUS
                        state.rpm = decoded['Engine_RPM']
                    elif msg.arbitration_id == 0x300: # VEHICLE_SPEED
                        state.speed = decoded['Speed_Kmh']
            except Exception:
                # Ignora mensagens não mapeadas no DBC
                pass

# ==========================================
# RTOS: TASK DE INTERFACE GRÁFICA (Tx - 500ms)
# ==========================================
def task_display_dashboard():
    """Renderiza o painel estático a 2Hz (500ms)."""
    CYCLE_TIME = 0.5 
    
    while True:
        start_time = time.time()
        
        # 1. Leitura rápida e segura do estado atual
        with state.lock:
            current_gear = state.gear
            current_rpm = state.rpm
            current_speed = state.speed
            
        # 2. Renderização (Limpa a tela e redesenha)
        clear_screen()
        print("========================================")
        print("      INSTRUMENT CLUSTER MODULE (ICM)   ")
        print("========================================")
        print(f" MARCHA      : [{current_gear}]")
        print(f" ROTACAO     : {current_rpm} RPM")
        print(f" VELOCIDADE  : {current_speed:.1f} km/h")
        print("========================================")
        print("Pressione Ctrl+C para desligar o painel.")

        # 3. RTOS vTaskDelay (Trava o loop em 500ms exatos)
        elapsed = time.time() - start_time
        time.sleep(max(0, CYCLE_TIME - elapsed))

# ==========================================
# INICIALIZAÇÃO
# ==========================================
if __name__ == "__main__":
    print("Iniciando Painel de Instrumentos...")
    time.sleep(1) # Pausa rápida para o usuário ler a inicialização
    
    # Inicia as Tasks em paralelo
    t_rx = threading.Thread(target=task_rx_network, daemon=True)
    t_display = threading.Thread(target=task_display_dashboard, daemon=True)
    
    t_rx.start()
    t_display.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        clear_screen()
        print("ICM Desligado pelo usuário.")
    finally:
        bus.shutdown()