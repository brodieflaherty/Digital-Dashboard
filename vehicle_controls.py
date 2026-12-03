import tkinter as tk
from PIL import Image, ImageTk
import socket
import json
import math


class Engine:
    """Engine physics simulation"""
    def __init__(self):
        self.speed = 0.0
        self.rpm = 800.0
        self.oil_temp = 235.0  # Start cold
        self.oil_temp_display = 235.0
        self.fuel_level = 200.0

        self.throttle = False
        self.brake = False

        self.max_speed = 160.0
        self.max_rpm = 7000.0
        self.max_oil_temp = 285.0
        self.max_fuel_level = 200.0
        
        # Oil temperature settings
        self.normal_oil_temp = 260.0  # Middle of gauge
        self.min_oil_temp = 235.0
        
        # Temperature change rates
        self.warmup_rate = 15.0  # degrees per second when warming up
        self.heat_rate = 2.5  # degrees per second when accelerating
        self.cool_rate = 3.0  # degrees per second when cooling

        # Fuel consumption parameters
        self.base_consumption = 0.005  # Fuel units per second at idle
        self.speed_consumption_factor = 0.0025  # Additional fuel per mph
        self.throttle_consumption_factor = 1.5  # Multiplier when accelerating

    def set_inputs(self, throttle: bool, brake: bool):
        self.throttle = throttle
        self.brake = brake

    def step(self, dt: float):
        """Advance engine state by dt seconds"""
        if self.throttle and not self.brake:
            self.speed += 30 * dt
            self.rpm += 1250 * dt
            if self.oil_temp >= self.normal_oil_temp:
                self.oil_temp += self.heat_rate * dt
        elif self.brake and not self.throttle:
            self.speed -= 120 * dt
            self.rpm -= 4000 * dt
            if self.oil_temp > self.normal_oil_temp:
                self.oil_temp -= self.cool_rate * dt
        else:
            self.speed -= 20 * dt
            self.rpm -= 800 * dt
            if self.oil_temp > self.normal_oil_temp:
                self.oil_temp -= self.cool_rate * dt
        
        # Always warm up to normal temp if below it
        if self.oil_temp < self.normal_oil_temp:
            self.oil_temp += self.warmup_rate * dt
        
        # Calculate fuel consumption
        fuel_consumption = self.calculate_fuel_consumption(dt)
        self.fuel_level -= fuel_consumption

        # Apply limits
        interpolation_speed = 5.0
        self.speed = max(0, min(self.speed, self.max_speed))
        self.rpm = max(800, min(self.rpm, self.max_rpm))
        self.oil_temp = max(self.min_oil_temp, min(self.oil_temp, self.max_oil_temp))
        self.oil_temp_display += (self.oil_temp - self.oil_temp_display) * interpolation_speed * dt
        self.fuel_level = max(0, min(self.fuel_level, self.max_fuel_level))

    def calculate_fuel_consumption(self, dt: float) -> float:
        """Calculate realistic fuel consumption"""
        consumption = self.base_consumption * dt
        consumption += self.speed * self.speed_consumption_factor * dt
        if self.throttle:
            consumption *= self.throttle_consumption_factor
        return consumption
    
    def snapshot(self) -> dict:
        return {
            "speed": round(self.speed, 1),
            "rpm": int(self.rpm),
            "oil_temp": int(self.oil_temp_display),
            "fuel_level": int(self.fuel_level),
            "throttle": self.throttle,
        }


class VehicleControls:
    """Combined controls for vehicle - pedals, blinkers, and warning indicators"""
    
    def __init__(self, display_ip="localhost", display_port=5005):
        # Engine
        self.engine = Engine()
        
        # Turn signal states
        self.left_turn = False
        self.right_turn = False
        
        # Warning indicator states
        self.brake_lining = False
        self.anti_lock = False
        self.brake = False
        self.park_brake = False
        self.oil = False
        self.battery = False
        
        # Additional indicator states
        self.fog_lights = False
        self.high_beams = False
        
        # UDP socket for sending to display
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.display_address = (display_ip, display_port)
        
        # GUI setup with horizontal layout
        self.root = tk.Tk()
        self.root.title("Vehicle Controls")
        self.root.configure(bg="gray20")
        
        # Create main container for horizontal layout
        main_container = tk.Frame(self.root, bg="gray20")
        main_container.pack(padx=10, pady=10)
        
        # Create frames in horizontal layout
        self.create_pedal_frame(main_container)
        self.create_blinker_frame(main_container)
        self.create_warning_frame(main_container)
        
        # Start update loop
        self.last_update = None
        self.update_engine()
        self.root.mainloop()
    
    def create_pedal_frame(self, parent):
        """Create pedal controls frame"""
        frame = tk.LabelFrame(parent, text="Pedal Controls", 
                             bg="gray20", fg="white", font=("Arial", 12, "bold"))
        frame.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        
        # Load pedal images
        try:
            gas_img_raw = Image.open("gas_pedal.png").resize((70, 110), Image.LANCZOS)
            brake_img_raw = Image.open("brake_pedal.png").resize((70, 110), Image.LANCZOS)

            self.gas_img = ImageTk.PhotoImage(gas_img_raw)
            self.brake_img = ImageTk.PhotoImage(brake_img_raw)
        except:
            print("Warning: Could not load pedal images")
            self.gas_img = None
            self.brake_img = None
        
        if self.gas_img and self.brake_img:
            # Create pedal buttons with images
            self.gas_button = tk.Button(frame, image=self.gas_img, borderwidth=3, bg="black")
            self.brake_button = tk.Button(frame, image=self.brake_img, borderwidth=3, bg="black")
        else:
            # Fallback text buttons
            self.gas_button = tk.Button(frame, text="GAS\nPEDAL", width=10, height=5, 
                                       bg="green", fg="white", font=("Arial", 14, "bold"))
            self.brake_button = tk.Button(frame, text="BRAKE\nPEDAL", width=10, height=5,
                                         bg="red", fg="white", font=("Arial", 14, "bold"))
        
        self.gas_button.grid(row=0, column=0, padx=20, pady=10,)
        self.brake_button.grid(row=0, column=1, padx=20, pady=10,)
        
        # Bind pedal events
        self.gas_button.bind("<ButtonPress-1>", lambda e: self.set_throttle(True))
        self.gas_button.bind("<ButtonRelease-1>", lambda e: self.set_throttle(False))
        self.gas_button.bind("<Leave>", lambda e: self.set_throttle(False))
        
        self.brake_button.bind("<ButtonPress-1>", lambda e: self.set_brake(True))
        self.brake_button.bind("<ButtonRelease-1>", lambda e: self.set_brake(False))
        self.brake_button.bind("<Leave>", lambda e: self.set_brake(False))
        
        # Display current values
        self.speed_label = tk.Label(frame, text="Speed: 0 mph", 
                                   bg="gray20", fg="white", font=("Arial", 14))
        self.rpm_label = tk.Label(frame, text="RPM: 800", 
                                 bg="gray20", fg="white", font=("Arial", 14))
        self.fuel_label = tk.Label(frame, text="Fuel: 200", 
                                  bg="gray20", fg="white", font=("Arial", 14))
        
        self.speed_label.grid(row=1, column=0, columnspan=2, pady=2)
        self.rpm_label.grid(row=2, column=0, columnspan=2, pady=2)
        self.fuel_label.grid(row=3, column=0, columnspan=2, pady=2)
        
        # Add trip odometer reset button
        self.trip_reset_btn = tk.Button(frame, text="Reset Trip Odometer", 
                                        command=self.reset_trip_odometer,
                                        bg="orange", fg="black", 
                                        font=("Arial", 10, "bold"),
                                        width=18, height=1)
        self.trip_reset_btn.grid(row=4, column=0, columnspan=2, pady=10)
    
    def create_blinker_frame(self, parent):
        """Create blinker controls frame"""
        frame = tk.LabelFrame(parent, text="Turn Signals", 
                             bg="gray20", fg="white", font=("Arial", 12, "bold"))
        frame.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")
        
        # Canvas for blinker visualization
        self.blinker_canvas = tk.Canvas(frame, width=400, height=300, 
                                       bg="gray20", highlightthickness=0)
        self.blinker_canvas.pack(pady=10)
        
        # Load blinker image
        try:
            self.blinker_image = Image.open("blinker.png").convert("RGBA")
        except:
            print("Warning: Could not load blinker.png")
            self.blinker_image = None
        
        # Blinker properties
        self.pivot_x = 250
        self.neutral_y = 150
        self.current_y = self.neutral_y
        self.blinker_angle = 0
        
        self.up_limit = 70
        self.down_limit = 230
        
        # Create blinker visual
        if self.blinker_image:
            self.tk_image = ImageTk.PhotoImage(self.blinker_image)
            self.blinker_id = self.blinker_canvas.create_image(
                self.pivot_x, self.current_y,
                image=self.tk_image,
                anchor="center"
            )
        else:
            self.blinker_id = self.blinker_canvas.create_rectangle(
                self.pivot_x - 150, self.current_y - 60,
                self.pivot_x + 10, self.current_y + 60,
                fill="orange", outline="black", width=2
            )
        
        # Status indicators
        self.left_indicator = self.blinker_canvas.create_oval(
            50, 245, 100, 295,
            fill="gray50", outline="black", width=2
        )
        self.right_indicator = self.blinker_canvas.create_oval(
            300, 245, 350, 295,
            fill="gray50", outline="black", width=2
        )
        
        # Labels
        self.blinker_canvas.create_text(75, 230, text="LEFT", fill="white", font=("Arial", 12, "bold"))
        self.blinker_canvas.create_text(325, 230, text="RIGHT", fill="white", font=("Arial", 12, "bold"))
        self.blinker_canvas.create_text(200, 20, text="Use Arrow Keys Up/Down", 
                                       fill="white", font=("Arial", 10))
        
        
        
        # Keyboard bindings
        self.root.bind("<Up>", lambda e: self.move_blinker_to(self.up_limit))
        self.root.bind("<Down>", lambda e: self.move_blinker_to(self.down_limit))
        self.root.bind("<space>", lambda e: self.move_blinker_to(self.neutral_y))
    
    def create_warning_frame(self, parent):
        """Create warning indicator controls frame with horizontal layout"""
        frame = tk.LabelFrame(parent, text="Warning Indicators", 
                             bg="gray20", fg="white", font=("Arial", 12, "bold"))
        frame.grid(row=0, column=2, padx=10, pady=10, sticky="nsew")
        
        button_style = {
            "width": 12,
            "height": 2,
            "font": ("Arial", 10, "bold",),
        }
        
        # Create ALL warning buttons including new ones
        # Row 0: Right side indicators
        self.brake_lining_btn = tk.Button(frame, text="Brake Lining", 
                                         command=lambda: self.toggle_warning("brake_lining"),
                                         bg="gray40", fg="black", **button_style)
        self.anti_lock_btn = tk.Button(frame, text="Anti-Lock", 
                                      command=lambda: self.toggle_warning("anti_lock"),
                                      bg="gray40", fg="black", **button_style)
        self.brake_btn = tk.Button(frame, text="Brake", 
                                  command=lambda: self.toggle_warning("brake"),
                                  bg="gray20", fg="black", **button_style)
        
        # Row 1: Right side continued
        self.park_brake_btn = tk.Button(frame, text="Park Brake", 
                                       command=lambda: self.toggle_warning("park_brake"),
                                       bg="gray40", fg="black", **button_style)
        self.oil_btn = tk.Button(frame, text="Oil", 
                                command=lambda: self.toggle_warning("oil"),
                                bg="gray40", fg="black", **button_style)
        self.battery_btn = tk.Button(frame, text="Battery", 
                                    command=lambda: self.toggle_warning("battery"),
                                    bg="gray40", fg="black", **button_style)
        
        # Row 2: Left side indicators
        self.fog_lights_btn = tk.Button(frame, text="Fog Lights", 
                                       command=lambda: self.toggle_warning("fog_lights"),
                                       bg="gray40", fg="black", **button_style)
        self.high_beams_btn = tk.Button(frame, text="High Beams", 
                                       command=lambda: self.toggle_warning("high_beams"),
                                       bg="gray40", fg="black", **button_style)
        
        # Horizontal grid layout (3 columns x 3 rows)
        self.brake_lining_btn.grid(row=0, column=0, padx=5, pady=5)
        self.anti_lock_btn.grid(row=0, column=1, padx=5, pady=5)
        self.brake_btn.grid(row=0, column=2, padx=5, pady=5)
        
        self.park_brake_btn.grid(row=1, column=0, padx=5, pady=5)
        self.oil_btn.grid(row=1, column=1, padx=5, pady=5)
        self.battery_btn.grid(row=1, column=2, padx=5, pady=5)
        
        self.fog_lights_btn.grid(row=2, column=0, padx=5, pady=5)
        self.high_beams_btn.grid(row=2, column=1, padx=5, pady=5)
        
        # Store button references
        self.warning_buttons = {
            "brake_lining": self.brake_lining_btn,
            "anti_lock": self.anti_lock_btn,
            "brake": self.brake_btn,
            "park_brake": self.park_brake_btn,
            "oil": self.oil_btn,
            "battery": self.battery_btn,
            "fog_lights": self.fog_lights_btn,
            "high_beams": self.high_beams_btn
        }
    
    # ========== Pedal Control Methods ==========
    
    def set_throttle(self, value: bool):
        self.engine.set_inputs(value, self.engine.brake)
    
    def set_brake(self, value: bool):
        self.engine.set_inputs(self.engine.throttle, value)
    
    def reset_trip_odometer(self):
        """Send signal to reset trip odometer"""
        self.send_trip_reset()
        print("Trip odometer reset signal sent")
    
    # ========== Blinker Control Methods ==========
    
   
    
    def move_blinker_to(self, y):
        self.set_blinker_position(y)
    
    def set_blinker_position(self, y):
        """Set the blinker Y position and update turn signals"""
        self.current_y = y
        
        # Update turn signal states based on position
        if self.current_y < (self.neutral_y - 30):
            self.right_turn = True
            self.left_turn = False
        elif self.current_y > (self.neutral_y + 30):
            self.left_turn = True
            self.right_turn = False
        else:
            self.right_turn = False
            self.left_turn = False
        
        # Calculate angle based on position
        position_ratio = (self.current_y - self.neutral_y) / (self.down_limit - self.neutral_y)
        self.blinker_angle = -position_ratio * 30  # Max 30 degrees rotation
        
        self.update_blinker_visual()
        self.send_data()
    
    def update_blinker_visual(self):
        """Update the blinker visual position and rotation"""
        if self.blinker_image:
            # Rotate the image
            rotated = self.blinker_image.rotate(
                -self.blinker_angle,
                resample=Image.BICUBIC,
                expand=True
            )
            
            # Calculate position offset
            original_half_width = self.blinker_image.width / 2
            angle_rad = math.radians(-self.blinker_angle)
            
            offset_x = original_half_width * (math.cos(angle_rad) - 1)
            offset_y = original_half_width * math.sin(angle_rad)
            
            self.tk_image = ImageTk.PhotoImage(rotated)
            
            adjusted_x = self.pivot_x - offset_x
            adjusted_y = self.current_y - offset_y
            
            self.blinker_canvas.coords(self.blinker_id, adjusted_x, adjusted_y)
            self.blinker_canvas.itemconfig(self.blinker_id, image=self.tk_image)
        else:
            # Update rectangle position
            self.blinker_canvas.coords(
                self.blinker_id,
                self.pivot_x - 150, self.current_y - 60,
                self.pivot_x + 10, self.current_y + 60
            )
        
        # Update indicator lights
        left_color = "green" if self.left_turn else "gray50"
        right_color = "green" if self.right_turn else "gray50"
        
        self.blinker_canvas.itemconfig(self.left_indicator, fill=left_color)
        self.blinker_canvas.itemconfig(self.right_indicator, fill=right_color)
    
    # ========== Warning Indicator Methods ==========
    
    def toggle_warning(self, warning_name):
        """Toggle a warning indicator on/off"""
        current_value = getattr(self, warning_name)
        new_value = not current_value
        setattr(self, warning_name, new_value)
        
        # Update button appearance with appropriate colors
        button = self.warning_buttons[warning_name]
        if new_value:
            # Different colors for different indicators
            if warning_name == "fog_lights":
                button.config(bg="green", fg="black", relief="sunken")
            elif warning_name == "high_beams":
                button.config(bg="blue", fg="black", relief="sunken")
            else:
                button.config(bg="red", fg="black", relief="sunken")
        else:
            button.config(bg="gray40", fg="black", relief="raised")
        
        self.send_data()
    
    # ========== Update and Send Methods ==========
    
    def update_engine(self):
        """Update engine physics and display"""
        import time
        
        now = time.time()
        if self.last_update is None:
            dt = 0.02
        else:
            dt = now - self.last_update
        self.last_update = now
        
        # Update engine
        self.engine.step(dt)
        
        # Update display labels
        self.speed_label.config(text=f"Speed: {int(self.engine.speed)} mph")
        self.rpm_label.config(text=f"RPM: {int(self.engine.rpm)}")
        self.fuel_label.config(text=f"Fuel: {int(self.engine.fuel_level)}")
        
        # Send data to display
        self.send_data()
        
        # Schedule next update (50 Hz)
        self.root.after(20, self.update_engine)
    
    def send_data(self):
        """Send all vehicle data to display via UDP"""
        data = {
            # Engine data
            "speed": round(self.engine.speed, 1),
            "rpm": int(self.engine.rpm),
            "oil_temp": int(self.engine.oil_temp_display),
            "fuel_level": int(self.engine.fuel_level),
            
            # Turn signals
            "left_turn": self.left_turn,
            "right_turn": self.right_turn,
            
            # Warning indicators (matching display2.py naming)
            "brake_lining": self.brake_lining,
            "anti_lock": self.anti_lock,
            "brake": self.brake,
            "park_brake": self.park_brake,
            "oil": self.oil,
            "battery": self.battery,
            
            # Additional indicators
            "fog_lights": self.fog_lights,
            "high_beams": self.high_beams
        }
        
        try:
            message = json.dumps(data).encode()
            self.sock.sendto(message, self.display_address)
        except Exception as e:
            print(f"Error sending data: {e}")
    
    def send_trip_reset(self):
        """Send trip odometer reset signal"""
        data = {
            "trip_reset": True
        }
        
        try:
            message = json.dumps(data).encode()
            self.sock.sendto(message, self.display_address)
        except Exception as e:
            print(f"Error sending trip reset: {e}")


if __name__ == "__main__":
    import sys
    
    # Check for command line arguments for IP address
    if len(sys.argv) > 1:
        display_ip = sys.argv[1]
    else:
        display_ip = "localhost"  # Change to "192.168.1.183" for Raspberry Pi
    
    print(f"Starting Vehicle Controls...")
    print(f"Sending to display at {display_ip}:5005")
    print()
    print("Controls:")
    print("  - Click and hold pedals to accelerate/brake")
    print("  - Move blinker up/down with arrow keys")
    print("  - Click warning indicator buttons to toggle them on/off")
    print("  - Fog Lights (green), High Beams (blue)")
    print("  - Reset Trip Odometer button resets the trip counter")
    
    controls = VehicleControls(display_ip=display_ip, display_port=5005)