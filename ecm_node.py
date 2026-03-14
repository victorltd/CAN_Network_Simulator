import can
import cantools
import time
import threading
import math

# 1. Carrega o contrato da rede
db = cantools.database.load_file('network_v1.dbc')
bus = can.interface.Bus(interface='udp_multicast', channel='224.0.0.1')

# ==========================================
# RTOS: MEMÓRIA COMPARTILHADA & MUTEX
# ==========================================
class VehicleState:
    def __init__(self):
        self.lock = threading.Lock() # O Mutex para evitar conflito de acesso
        self.current_gear = 0        # 0 = Neutro
        self.current_rpm = 800.0     # Marcha lenta (Idle)

state = VehicleState()

# Constantes Físicas do Veículo
R_w = 0.326
n_d = 3.553
n_g_map = {1: 3.83, 2: 2.36, 3: 1.69, 4: 1.31, 5: 1.00}
rpm_limits = {0: 800, 1: 4000, 2: 4800, 3: 5600, 4: 6400, 5: 7200}

# ==========================================
# RTOS: TASK DE RECEPÇÃO (Rx - Event Driven)
# ==========================================
def task_rx_gearbox():
    """Fica escutando o barramento para capturar a marcha atualizada (M1)."""
    while True:
        msg = bus.recv(timeout=1.0)
        if msg and msg.arbitration_id == 0x100: # ID do GEARBOX_STATUS
            decoded = db.decode_message(msg.arbitration_id, msg.data)
            
            # Adquire o Mutex para escrever na memória com segurança
            with state.lock:
                state.current_gear = decoded['Current_Gear']

# ==========================================
# RTOS: TASK DO MOTOR (Tx - 100ms)
# ==========================================
def task_tx_engine_rpm():
    """Calcula a rampa de RPM e transmite M2 a 10Hz."""
    CYCLE_TIME = 0.1 # 100ms
    
    while True:
        start_time = time.time()
        
        # 1. Processamento (Lógica da Rampa - Opção 1)
        with state.lock: # Adquire Mutex para ler e alterar
            gear = state.current_gear
            limit = rpm_limits.get(gear, 800)
            
            if gear > 0:
                state.current_rpm += 50.0 # Rampa de subida
                if state.current_rpm > limit:
                    state.current_rpm = limit # Satura no limite da marcha
            else:
                state.current_rpm -= 100.0 # Rampa de descida se cair em neutro
                if state.current_rpm < 800.0:
                    state.current_rpm = 800.0
            
            rpm_to_send = state.current_rpm

        # 2. Transmissão
        data = db.get_message_by_name('ENGINE_STATUS').encode({'Engine_RPM': int(rpm_to_send)})
        msg = can.Message(arbitration_id=0x200, data=data, is_extended_id=False)
        bus.send(msg)
        print(f"[ECM] Tx M2 -> RPM: {int(rpm_to_send)}")

        # 3. RTOS vTaskDelay (Compensa o tempo de execução do código)
        elapsed = time.time() - start_time
        time.sleep(max(0, CYCLE_TIME - elapsed))

# ==========================================
# RTOS: TASK DE CINEMÁTICA (Tx - 250ms)
# ==========================================
def task_tx_vehicle_speed():
    """Aplica a fórmula física e transmite M3 a 4Hz."""
    CYCLE_TIME = 0.25 # 250ms
    
    while True:
        start_time = time.time()
        
        # 1. Leitura das variáveis atuais
        with state.lock:
            gear = state.current_gear
            rpm = state.current_rpm
        
        # 2. Processamento Matemático
        if gear == 0:
            speed_kmh = 0.0
        else:
            n_g = n_g_map.get(gear, 1.0)
            # A sua fórmula + conversão para km/h
            speed_kmh = (rpm * 2 * math.pi * R_w * 60) / (1000 * n_g * n_d)

        # 3. Transmissão
        data = db.get_message_by_name('VEHICLE_SPEED').encode({'Speed_Kmh': speed_kmh})
        msg = can.Message(arbitration_id=0x300, data=data, is_extended_id=False)
        bus.send(msg)
        print(f"[ECM] Tx M3 -> Speed: {speed_kmh:.1f} km/h")

        # 4. RTOS vTaskDelay
        elapsed = time.time() - start_time
        time.sleep(max(0, CYCLE_TIME - elapsed))

# ==========================================
# INICIALIZAÇÃO DO "SISTEMA OPERACIONAL"
# ==========================================
if __name__ == "__main__":
    print("ECM (Engine Control Module) Iniciado.")
    print("Iniciando Scheduler de Tasks (RTOS)...")
    
    # Cria as Threads (Tasks) configuradas como Daemons (morrem ao fechar o script)
    t_rx = threading.Thread(target=task_rx_gearbox, daemon=True)
    t_rpm = threading.Thread(target=task_tx_engine_rpm, daemon=True)
    t_speed = threading.Thread(target=task_tx_vehicle_speed, daemon=True)
    
    # Dá o boot nas Tasks
    t_rx.start()
    t_rpm.start()
    t_speed.start()
    
    # Mantém o processo principal vivo
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nECM Desligado pelo usuário.")
    finally:
        bus.shutdown()