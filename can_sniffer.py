import can
import time

# Configuração da interface CAN (UDP Multicast, igual ao simulador)
bus = can.interface.Bus(interface='udp_multicast', channel='224.0.0.1')

def can_sniffer():
    print("CAN Sniffer iniciado. Pressione Ctrl+C para sair.")
    try:
        while True:
            msg = bus.recv(timeout=1)
            if msg:
                # Exibe ID e dados brutos em hexadecimal
                print(f"ID: 0x{msg.arbitration_id:03X}  Data: {' '.join(f'{b:02X}' for b in msg.data)}")
    except KeyboardInterrupt:
        print("\nSniffer finalizado.")
    finally:
        bus.shutdown()

if __name__ == "__main__":
    can_sniffer()
