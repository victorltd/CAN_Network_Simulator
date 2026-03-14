import can
import cantools
import time
import threading
import os

# 1. Carregar o contrato da rede (Versão 2)
db = cantools.database.load_file('network_v1.dbc')
bus = can.interface.Bus(interface='udp_multicast', channel='224.0.0.1')

# ==========================================
# RTOS: MEMÓRIA COMPARTILHADA (ESTADO DO PAINEL)
# ==========================================
class DashboardState:
    def __init__(self):
        self.lock = threading.Lock()
        # Sinais da Transmissão (0x100)
        self.gear = 0
        self.clutch = 0
        self.trans_temp = 0
        # Sinais do Motor (0x200)
        self.rpm = 0
        self.throttle = 0.0
        self.engine_temp = 0
        # Dinâmica do Veículo (0x300)
        self.speed = 0.0
        self.brake = 0
        self.fuel = 0.0
        self.odometer = 0.0

state = DashboardState()

def clear_screen():
    """Limpa a consola dependendo do Sistema Operativo."""
    os.system('cls' if os.name == 'nt' else 'clear')

# ==========================================
# RTOS: TASK DE RECEÇÃO (Rx - Escuta Contínua)
# ==========================================
def task_rx_network():
    """Escuta todas as mensagens e atualiza o estado interno instantaneamente."""
    while True:
        msg = bus.recv(timeout=1.0)
        if msg:
            try:
                decoded = db.decode_message(msg.arbitration_id, msg.data)
                
                with state.lock:
                    if msg.arbitration_id == 0x100:   # GEARBOX_STATUS
                        state.gear = decoded.get('Current_Gear', 0)
                        state.clutch = decoded.get('Clutch_Engaged', 0)
                        state.trans_temp = decoded.get('Transmission_Temp', 0)
                        
                    elif msg.arbitration_id == 0x200: # ENGINE_STATUS
                        state.rpm = decoded.get('Engine_RPM', 0)
                        state.throttle = decoded.get('Throttle_Position', 0.0)
                        state.engine_temp = decoded.get('Engine_Temp', 0)
                        
                    elif msg.arbitration_id == 0x300: # VEHICLE_DYNAMICS
                        state.speed = decoded.get('Speed_Kmh', 0.0)
                        state.brake = decoded.get('Brake_Pedal_Active', 0)
                        state.fuel = decoded.get('Fuel_Consumption', 0.0)
                        state.odometer = decoded.get('Odometer_Km', 0.0)
            except Exception:
                pass

# ==========================================
# RTOS: TASK DO ECRÃ (Tx - 500ms / 2Hz)
# ==========================================
def task_display_dashboard():
    """Renderiza a telemetria do painel a cada meio segundo."""
    CYCLE_TIME = 0.5 
    
    while True:
        start_time = time.time()
        
        # Leitura rápida para não bloquear a receção
        with state.lock:
            gear = state.gear
            clutch = "LIGADA" if state.clutch == 1 else "DESLIGADA"
            t_temp = state.trans_temp
            
            rpm = state.rpm
            throttle = state.throttle
            e_temp = state.engine_temp
            
            speed = state.speed
            brake = "ON" if state.brake == 1 else "OFF"
            fuel = state.fuel
            odo = state.odometer
            
        # Formatação do Ecrã
        clear_screen()
        print("==================================================")
        print("          INSTRUMENT CLUSTER MODULE (ICM)         ")
        print("==================================================")
        print(" [ INFO DE CONDUÇÃO ]")
        print(f"  Velocidade  : {speed:6.1f} km/h")
        print(f"  Rotação     : {rpm:6d} RPM")
        print(f"  Marcha      : {gear}       (Embraiagem: {clutch})")
        print(f"  Odómetro    : {odo:6.3f} km")
        print("")
        print(" [ POWERTRAIN & TELEMETRIA ]")
        print(f"  Acelerador  : {throttle:6.1f} %")
        print(f"  Travão      : {brake}")
        print(f"  Consumo Inst: {fuel:6.1f} L/100km")
        print(f"  Temp Motor  : {e_temp:6d} °C")
        print(f"  Temp Transm.: {t_temp:6d} °C")
        print("==================================================")
        print(" Pressione Ctrl+C para desligar o painel.")

        elapsed = time.time() - start_time
        time.sleep(max(0, CYCLE_TIME - elapsed))

if __name__ == "__main__":
    print("A iniciar o Painel de Instrumentos...")
    time.sleep(1)
    
    t_rx = threading.Thread(target=task_rx_network, daemon=True)
    t_display = threading.Thread(target=task_display_dashboard, daemon=True)
    
    t_rx.start()
    t_display.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        clear_screen()
        print("ICM Desligado pelo utilizador.")
    finally:
        bus.shutdown()