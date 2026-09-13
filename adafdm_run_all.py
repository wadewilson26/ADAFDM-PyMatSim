import os
import subprocess
import sys
import time

def print_header():
    print("\n" + "="*60)
    print(" 🚀 ADAFDM MASTER CONTROL DASHBOARD")
    print("="*60)
    print(" 1. [Pillar 1] Theoretical Baseline (Python BER & Mission)")
    print(" 2. [Pillar 2] Adaptive Mission Co-Simulation (MATLAB Dashboard)")
    print(" 3. [Pillar 3] Physical Acoustic HITL Radar (Audio/Airwaves)")
    print(" 4. Exit")
    print("="*60)

def run_python_script(script_name):
    if not os.path.exists(script_name):
        print(f"\n❌ Error: Could not find '{script_name}' in this directory.")
        return
    print(f"\n🟢 Launching {script_name}...")
    try:
        subprocess.run([sys.executable, script_name])
    except KeyboardInterrupt:
        # This prevents the master dashboard from crashing when you press Ctrl+C
        pass
    print(f"\n✅ Returned to Master Dashboard.")
def run_matlab_script(script_name):
    if not os.path.exists(script_name):
        print(f"\n❌ Error: Could not find '{script_name}' in this directory.")
        return
    print(f"\n🟢 Booting MATLAB Engine for {script_name}...")
    # This command launches MATLAB in the command line without the heavy GUI
    matlab_cmd = f"matlab -batch \"run('{script_name}')\""
    subprocess.run(matlab_cmd, shell=True)

def main():
    while True:
        print_header()
        choice = input("Select a deployment module (1-4): ").strip()

        if choice == '1':
            # Runs your original 5-graph theoretical simulation
            run_python_script("run_experiments.py") 
            
        elif choice == '2':
            # Runs the Mathematically Rigorous MATLAB 6-Panel Dashboard
            run_matlab_script("simulate_mission.m") 
            
        elif choice == '3':
            print("\n--- ACOUSTIC HARDWARE-IN-THE-LOOP (PILLAR 3) ---")
            print("A. Demo 1: Live UDP Control Plane (Continuous Walking & Phone UI)")
            print("B. Demo 2: Static BER Validation (Math/Acoustic Demodulation)")
            print("C. Utility: Generate TX Audio Files")
            sub_choice = input("Select A, B, or C: ").strip().upper()
            
            if sub_choice == 'A':
                # Launches your new seamless asynchronous tracking script
                run_python_script("live_control_plane.py")
            elif sub_choice == 'B':
                # Launches your older script to prove the BER math works
                run_python_script("acoustic_rx_hitl_graphs.py")
            elif sub_choice == 'C':
                # Runs your file generation utility
                run_python_script("acoustic_tx_hitl.py")
            else:
                print("Invalid selection. Returning to main menu.")
                
        elif choice == '4':
            print("\nShutting down Master Controller. Goodbye!\n")
            break
        else:
            print("\n⚠️ Invalid selection. Please enter 1, 2, 3, or 4.")
            time.sleep(1)

if __name__ == "__main__":
    main()