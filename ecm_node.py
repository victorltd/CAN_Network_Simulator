import can
import cantools
import time
import threading
import math

db = cantools.database.load_file('network_v1.dbc')
bus = can.interface.Bus(interface='udp_multicast', channel='224.0.0.1')

class VehicleState:
    def __init__(self):
        self.lock = threading.Lock()
        self.current_gear = 0
        self.current_rpm = 800.0
        self.engine_temp = 25.0
        self.throttle = 0.0
        self.odometer = 0.0 # Inicia o carro com 0 km rodados

state = VehicleState()

# Constantes Físicas
R_w = 0.326
n_d = 3.553
n_g_map = {1: 3.83, 2: 2.36, 3: 1.69, 4: 1.31, 5: 1.00}
rpm_limits = {0: 800, 1: 4000, 2: 4800, 3: 5600, 4: 6400, 5: 7200}

def task_rx_gearbox():
    while True:
        msg = bus.recv(timeout=1.0)
        if msg and msg.arbitration_id == 0x100:
            decoded = db.decode_message(msg.arbitration_id, msg.data)
            with state.lock:
                state.current_gear = decoded['Current_Gear']

def task_tx_engine():
    CYCLE_TIME = 0.1
    while True:
        start_time = time.time()
        
        with state.lock:
            gear = state.current_gear
            limit = rpm_limits.get(gear, 800)
            
            # Dinâmica do RPM e Acelerador
            if gear > 0:
                if state.current_rpm < limit:
                    state.current_rpm += 50.0
                    state.throttle = 80.0 # Acelerando forte
                else:
                    state.current_rpm = limit
                    state.throttle = 25.0 # Mantendo velocidade
            else:
                state.current_rpm -= 100.0
                state.throttle = 0.0 # Pé fora do acelerador
                if state.current_rpm < 800.0: state.current_rpm = 800.0
            
            # Dinâmica Térmica (Esquenta proporcional ao RPM)
            if state.engine_temp < 90.0:
                state.engine_temp += (state.current_rpm / 10000.0) * CYCLE_TIME
            
            rpm = state.current_rpm
            throttle = state.throttle
            temp = state.engine_temp

        data = db.get_message_by_name('ENGINE_STATUS').encode({
            'Engine_RPM': int(rpm),
            'Throttle_Position': throttle,
            'Engine_Temp': int(temp)
        })
        bus.send(can.Message(arbitration_id=0x200, data=data, is_extended_id=False))
        
        # LOG RESTAURADO: Visualização da Mensagem M2 no Terminal
        print(f"[ECM] Tx M2 -> RPM: {int(rpm)} | Thr: {throttle:.1f}% | Temp: {int(temp)}°C")
        
        elapsed = time.time() - start_time
        time.sleep(max(0, CYCLE_TIME - elapsed))

def task_tx_dynamics():
    CYCLE_TIME = 0.25
    while True:
        start_time = time.time()
        
        with state.lock:
            gear = state.current_gear
            rpm = state.current_rpm
            throttle = state.throttle
            
            # Cálculo de Velocidade
            if gear == 0:
                speed_kmh = 0.0
            else:
                n_g = n_g_map.get(gear, 1.0)
                speed_kmh = (rpm * 2 * math.pi * R_w * 60) / (1000 * n_g * n_d)

            # INTEGRAÇÃO DO ODOMETRO (Distância = Velocidade * Tempo)
            speed_ms = speed_kmh / 3.6
            distance_meters = speed_ms * CYCLE_TIME
            state.odometer += (distance_meters / 1000.0) # Acumula em km
            
            # Simulação de Consumo de Combustível
            fuel = 0.0
            if speed_kmh > 0:
                fuel = 5.0 + (throttle * 0.1) + (rpm / 1000.0)
            
            odometer = state.odometer

        data = db.get_message_by_name('VEHICLE_DYNAMICS').encode({
            'Speed_Kmh': speed_kmh,
            'Brake_Pedal_Active': 0,
            'Fuel_Consumption': fuel,
            'Odometer_Km': odometer
        })
        bus.send(can.Message(arbitration_id=0x300, data=data, is_extended_id=False))
        
        # LOG RESTAURADO: Visualização da Mensagem M3 no Terminal
        print(f"[ECM] Tx M3 -> Speed: {speed_kmh:.1f} km/h | Fuel: {fuel:.1f} L/100km | Odo: {odometer:.3f} km")
        
        elapsed = time.time() - start_time
        time.sleep(max(0, CYCLE_TIME - elapsed))

if __name__ == "__main__":
    print("ECM V2 Iniciado (RPM, Vel, Odometer, Temp, Fuel).")
    t_rx = threading.Thread(target=task_rx_gearbox, daemon=True)
    t_eng = threading.Thread(target=task_tx_engine, daemon=True)
    t_dyn = threading.Thread(target=task_tx_dynamics, daemon=True)
    t_rx.start()
    t_eng.start()
    t_dyn.start()
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt: pass
    finally: bus.shutdown()