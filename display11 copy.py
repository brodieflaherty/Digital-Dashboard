import tkinter as tk
from PIL import Image, ImageTk
import socket
import json
import threading
import math

class ScrollingDigit:
    def __init__(self, canvas, x, y, width, height, bg_color="black", text_color="white"):
        self.canvas = canvas
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.bg_color = bg_color
        self.text_color = text_color
        
        self.current_value = 0
        self.target_value = 0
        self.scroll_offset = 0.0  # For smooth animation
        
        # Create rectangle background for this digit
        self.bg = canvas.create_rectangle(
            x, y, x + width, y + height,
            fill=bg_color, outline="#444444", width=1
        )
        
        # Create text items for previous, current, and next digit
        self.text_ids = []
        for i in range(3):
            text_id = canvas.create_text(
                x + width//2, 
                y + height//2,
                text="0",
                fill=text_color,
                font=("Courier", 18, "bold"),
                anchor="center"
            )
            self.text_ids.append(text_id)
    
    def set_value(self, value):
        self.target_value = value % 10
        
    def update(self):
        if self.target_value != self.current_value:
            # Scroll towards target
            self.scroll_offset += 0.15  # Animation speed
            
            if self.scroll_offset >= 1.0:
                # Finished scrolling to next digit
                self.scroll_offset = 0.0
                self.current_value = self.target_value
        
        self.draw()
    
    def draw(self):
        prev_digit = (self.current_value - 1) % 10
        curr_digit = self.current_value
        next_digit = (self.current_value + 1) % 10
        
        # Calculate vertical offset based on scroll position
        base_y = self.y + self.height // 2
        scroll_pixels = self.scroll_offset * self.height
        
        # Position the three digits (previous, current, next)
        digits = [prev_digit, curr_digit, next_digit]
        for i, (text_id, digit) in enumerate(zip(self.text_ids, digits)):
            y_pos = base_y - scroll_pixels + (i - 1) * self.height
            self.canvas.coords(text_id, self.x + self.width//2, y_pos)
            self.canvas.itemconfig(text_id, text=str(digit))
            
            # Hide digits that are outside the visible area
            if abs(y_pos - base_y) < self.height // 2:
                self.canvas.itemconfig(text_id, state="normal")
            else:
                self.canvas.itemconfig(text_id, state="hidden")


class TripOdometer:
    """Trip odometer with 4 digits (000.0 to 999.9) using ScrollingDigit"""
    def __init__(self, canvas, x, y):
        self.canvas = canvas
        self.x = x
        self.y = y
        self.digit_width = 20
        self.digit_height = 30
        self.current_miles = 0.0  # Track to tenths place
        
        # 4 digits: hundreds, tens, ones, tenths
        num_digits = 4
        
        # Calculate center position
        total_width = num_digits * self.digit_width
        start_x = x - total_width // 2
        
        # Create background panel
        panel_padding = 0
        self.panel = canvas.create_rectangle(
            start_x - panel_padding,
            y - panel_padding,
            start_x + total_width + panel_padding,
            y + self.digit_height + panel_padding,
            fill="black",
            outline="black",
            width=2
        )
        
        
        
        # Create the 4 digits (3 for whole numbers, 1 for decimal)
        self.digits = []
        tenths_gap = self.digit_width // 2  # Gap before tenths digit
        
        for i in range(num_digits):
            if i < 3:
                # First 3 digits (hundreds, tens, ones) - normal positioning
                digit_x = start_x + i * self.digit_width
                digit = ScrollingDigit(
                    canvas,
                    digit_x,
                    y,
                    self.digit_width,
                    self.digit_height
                )
            else:
                # Tenths digit - add gap and use white background with black text
                digit_x = start_x + i * self.digit_width + tenths_gap
                digit = ScrollingDigit(
                    canvas,
                    digit_x,
                    y,
                    self.digit_width,
                    self.digit_height,
                    bg_color="white",
                    text_color="black"
                )
            self.digits.append(digit)
        
        # Create decimal point between digit 2 and 3 (adjusted for gap)
        self.decimal_point = canvas.create_oval(
            start_x + 3 * self.digit_width + tenths_gap - 4,
            y + self.digit_height - 8,
            start_x + 3 * self.digit_width + tenths_gap - 1,
            y + self.digit_height - 5,
            fill="white",
            outline="white"
        )
    
    def reset(self):
        """Reset trip odometer to 0"""
        self.current_miles = 0.0
        self.update_display()
    
    def increment(self, amount):
        """Add miles to trip odometer"""
        self.current_miles += amount
        
        # Cap at 999.9
        if self.current_miles > 999.9:
            self.current_miles = 999.9
        
        self.update_display()
    
    def set_miles(self, miles):
        """Set trip odometer to specific value"""
        self.current_miles = min(miles, 999.9)
        self.update_display()
    
    def update_display(self):
        """Update digit values based on current miles"""
        # Convert to tenths (e.g., 12.3 miles = 123 tenths)
        display_tenths = int(self.current_miles * 10)
        
        # Cap at 9999 tenths (999.9 miles)
        if display_tenths > 9999:
            display_tenths = 9999
        
        # Update each digit (same logic as regular odometer)
        value = display_tenths
        for digit in reversed(self.digits):
            digit.set_value(value % 10)
            value //= 10
    
    def update_animation(self):
        """Update the scrolling animation for all digits"""
        for digit in self.digits:
            digit.update()


class Odometer:
    def __init__(self, canvas, x, y, num_digits=6):
        self.canvas = canvas
        self.x = x
        self.y = y
        self.num_digits = num_digits
        self.digit_width = 20
        self.digit_height = 30
        self.current_miles = 0.0
        
        # Calculate center position
        total_width = self.num_digits * self.digit_width
        start_x = x - total_width // 2
        
        # Create background panel
        panel_padding = 0
        self.panel = canvas.create_rectangle(
            start_x - panel_padding,
            y - panel_padding,
            start_x + total_width + panel_padding,
            y + self.digit_height + panel_padding,
            fill="black",
            outline="black",
            width=2
        )
        
        # Create "MILES" label
        self.label = canvas.create_text(
            x, y - 18,
            fill="#999999",
            font=("Arial", 9, "bold")
        )
        
        # Create the 6 digits
        self.digits = []
        for i in range(self.num_digits):
            digit_x = start_x + i * self.digit_width
            digit = ScrollingDigit(
                canvas,
                digit_x,
                y,
                self.digit_width,
                self.digit_height
            )
            self.digits.append(digit)
    
    def set_miles(self, miles):
        self.current_miles = miles
        display_miles = int(miles)
        
        # Cap at 999999
        if display_miles > 999999:
            display_miles = 999999
        
        # Update each digit
        value = display_miles
        for digit in reversed(self.digits):
            digit.set_value(value % 10)
            value //= 10
    
    def increment(self, amount):
        self.current_miles += amount
        
        # Cap at 999999
        if self.current_miles > 999999:
            self.current_miles = 999999
        
        display_miles = int(self.current_miles)
        
        # Update digits
        value = display_miles
        for digit in reversed(self.digits):
            digit.set_value(value % 10)
            value //= 10
    
    def update_animation(self):
        for digit in self.digits:
            digit.update()

class Dashboard:
    def __init__(self, listen_port=5005):
        self.rpm = 800
        self.speed = 0.0
        self.oil_temp = 235.0
        self.fuel_level = 200.0
        self.running = True

        self.rpm_display = 800.0
        self.speed_display = 0.0
        self.oil_temp_display = 235.0
        self.fuel_level_display = 200.0
        self.mileage_display = 160.0

        self.left_turn = False
        self.right_turn = False
        self.blink_state = False
        self.blink_counter = 0

        # Warning indicators
        self.brake_lining = False
        self.anti_lock = False
        self.brake = False
        self.park_brake = False
        self.oil = False
        self.battery = False
        
        # Additional lower box indicators
        self.fog_lights = False
        self.high_beams = False
        
        # Configuration: Set to True to use trip odometer for fuel consumption
        self.use_trip_for_fuel = False
        self.max_trip_miles = 300.0  # Miles per full tank

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("0.0.0.0", listen_port))
        self.sock.settimeout(0.1)
        
        self.root = tk.Tk()
        self.root.title("Vehicle Dashboard")
        self.root.configure(bg="black")
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        
        try:
            self.bg_image = Image.open("pic.png")
            
            screen_width = self.root.winfo_screenwidth() - 100
            screen_height = self.root.winfo_screenheight() - 100
            
            scale_width = screen_width / self.bg_image.width
            scale_height = screen_height / self.bg_image.height
            self.scale_factor = min(scale_width, scale_height)
            
            print(f"Original image size: {self.bg_image.width}x{self.bg_image.height}")
            print(f"Screen size: {screen_width}x{screen_height}")
            print(f"Scale factor: {self.scale_factor:.3f}")
            
            new_width = int(self.bg_image.width * self.scale_factor)
            new_height = int(self.bg_image.height * self.scale_factor)
            self.bg_image = self.bg_image.resize((new_width, new_height), Image.LANCZOS)
            
            print(f"Scaled image size: {new_width}x{new_height}")
            
            self.bg_photo = ImageTk.PhotoImage(self.bg_image)
            
            tank_width = 33
            tank_height = 22
            self.tank_image = Image.open("tank.png").resize((tank_width, tank_height), Image.LANCZOS)
            self.tank_photo = ImageTk.PhotoImage(self.tank_image)

            battery_width = 28
            battery_height = 18
            self.battery_image = Image.open("battery.png").resize((battery_width, battery_height), Image.LANCZOS)
            self.battery_photo = ImageTk.PhotoImage(self.battery_image)
            
            lights_width = 28
            lights_height = 18
            self.fog_lights_image = Image.open("fog_lights.png").resize((lights_width, lights_height), Image.LANCZOS)
            self.fog_lights_photo = ImageTk.PhotoImage(self.fog_lights_image)

            high_beams_width = 28
            high_beams_height = 18
            self.high_beams_image = Image.open("high_beams.png").resize((high_beams_width, high_beams_height), Image.LANCZOS)
            self.high_beams_photo = ImageTk.PhotoImage(self.high_beams_image)
            
            self.canvas = tk.Canvas(
                self.root,
                width=self.bg_image.width,
                height=self.bg_image.height,
                bg="black",
                highlightthickness=0
            )
            self.canvas.pack()
            
            self.canvas.create_image(0, 0, anchor="nw", image=self.bg_photo)
            
        except Exception as e:
            print(f"Error loading dashboard image: {e}")
            print("Make sure 'pic.png' is in the same directory")
            self.root.destroy()
            return
        
        self.speed_center_x = 410
        self.speed_center_y = 245
        self.speed_radius = int(640 * self.scale_factor)
        self.speed_min_angle = 130
        self.speed_max_angle = 50
        self.speed_max_value = 160
        
        self.rpm_center_x = 959
        self.rpm_center_y = 245
        self.rpm_radius = int(640 * self.scale_factor)
        self.rpm_min_angle = 126
        self.rpm_max_angle = 24
        self.rpm_max_value = 7000

        self.oil_temp_center_x = 686
        self.oil_temp_center_y = 185
        self.oil_temp_radius = int(265 * self.scale_factor)
        self.oil_temp_min_angle = 223
        self.oil_temp_max_angle = 319
        self.oil_temp_max_value = 285

        self.fuel_level_center_x = 686
        self.fuel_level_center_y = 375
        self.fuel_level_radius = int(265 * self.scale_factor)
        self.fuel_level_min_angle = 223
        self.fuel_level_max_angle = 350
        self.fuel_level_max_value = 285

        # Mileage gauge (bottom right)
        self.mileage_center_x = 959
        self.mileage_center_y = 250
        self.mileage_radius = 133
        self.mileage_min_angle = 397
        self.mileage_max_angle = 142
        self.mileage_min_value = 150
        self.mileage_max_value = 160
        
        # Initialize needle IDs to None
        self.speed_needle = None
        self.rpm_needle = None
        self.oil_temp_needle = None
        self.fuel_level_needle = None
        self.mileage_needle = None
        self.center_cap_one = None
        self.center_cap_two = None
        self.left_blinker = None
        self.right_blinker = None
        
        # Initialize box IDs
        self.box1 = None
        self.box2 = None
        self.box3 = None
        self.box4 = None
        self.box5 = None
        self.box6 = None
        self.box7 = None
        self.box8 = None
        self.box9 = None
        self.box10 = None
        self.blockbox1 = None
        self.blockbox2 = None
        
        # Draw STATIC elements once (these never change)
        self.draw_static_elements()
        
        # Create needles once
        ##self.create_needles()
        
        # Create regular odometer
        odometer_x = self.speed_center_x
        odometer_y = 187  # 80 pixels above center
        self.odometer = Odometer(self.canvas, odometer_x, odometer_y)
        
        # Create trip odometer (positioned below speed gauge center cap)
        trip_x = self.speed_center_x + 10
        trip_y = self.speed_center_y + 28  # Below the center cap
        self.trip_odometer = TripOdometer(self.canvas, trip_x, trip_y)
        self.create_needles()

        # Load saved odometer value (regular odometer persists)
        self.load_odometer()
        
        # Trip odometer always starts at 0
        self.trip_odometer.reset()
        
        # Start UDP listener thread
        self.udp_thread = threading.Thread(target=self.udp_listener, daemon=True)
        self.udp_thread.start()
        
        # Start update loop
        self.update_display()
        
    def udp_listener(self):
        while self.running:
            try:
                data, addr = self.sock.recvfrom(1024)
                snapshot = json.loads(data.decode())
                
                # Update values from snapshot
                if "rpm" in snapshot:
                    self.rpm = snapshot["rpm"]
                if "speed" in snapshot:
                    self.speed = snapshot["speed"]
                if "oil_temp" in snapshot:
                    self.oil_temp = snapshot["oil_temp"]
                if "fuel_level" in snapshot:
                    self.fuel_level = snapshot["fuel_level"]
                if "left_turn" in snapshot:
                    self.left_turn = snapshot["left_turn"]
                if "right_turn" in snapshot:
                    self.right_turn = snapshot["right_turn"]
                    
                # Warning indicators
                if "brake_lining" in snapshot:
                    self.brake_lining = snapshot["brake_lining"]
                if "anti_lock" in snapshot:
                    self.anti_lock = snapshot["anti_lock"]
                if "brake" in snapshot:
                    self.brake = snapshot["brake"]
                if "park_brake" in snapshot:
                    self.park_brake = snapshot["park_brake"]
                if "oil" in snapshot:
                    self.oil = snapshot["oil"]
                if "battery" in snapshot:
                    self.battery = snapshot["battery"]
                
                # Additional indicators
                if "fog_lights" in snapshot:
                    self.fog_lights = snapshot["fog_lights"]
                if "high_beams" in snapshot:
                    self.high_beams = snapshot["high_beams"]
                
                # Trip odometer reset
                if "trip_reset" in snapshot and snapshot["trip_reset"]:
                    self.trip_odometer.reset()
                    print("Trip odometer reset to 0.0")

            except socket.timeout:
                continue
            except Exception as e:
                print(f"UDP Error: {e}")
    
    def angle_to_coords(self, center_x, center_y, radius, angle_deg):
        angle_rad = math.radians(angle_deg)
        x = center_x + radius * math.cos(angle_rad)
        y = center_y + radius * math.sin(angle_rad)
        return x, y
    
    def value_to_angle(self, value, min_val, max_val, min_angle, max_angle):
        # Clamp value to range
        value = max(min_val, min(value, max_val))
        
        # Calculate proportion
        proportion = (value - min_val) / (max_val - min_val)
        
        # Calculate angle (accounting for wraparound)
        angle_range = max_angle - min_angle
        if angle_range < 0:
            angle_range += 360
        
        angle = min_angle + (proportion * angle_range)
        
        # Normalize angle
        if angle < 0:
            angle += 360
        
        return angle
    
    def rounded_rectangle(self, canvas, x1, y1, x2, y2, r, **kwargs):
        points = [
            x1+r, y1,
            x2-r, y1,
            x2, y1,
            x2, y1+r,
            x2, y2-r,
            x2, y2,
            x2-r, y2,
            x1+r, y2,
            x1, y2,
            x1, y2-r,
            x1, y1+r,
            x1, y1
        ]
        return canvas.create_polygon(points, smooth=True, **kwargs)

    
    def draw_static_elements(self):
        """Draw elements that never change - only called ONCE in __init__"""
        # Draw boxes (static - these never change)
        self.box1 = self.canvas.create_rectangle(625, 227, 748, 235, fill="black", outline="black", width=2)
        self.box2 = self.canvas.create_rectangle(625, 227, 612, 235, fill="black", outline="black", width=2)
        self.box3 = self.canvas.create_rectangle(642, 227, 629, 235, fill="black", outline="black", width=2)
        self.box4 = self.canvas.create_rectangle(659, 227, 646, 235, fill="black", outline="black", width=2)
        self.box5 = self.canvas.create_rectangle(676, 227, 663, 235, fill="black", outline="black", width=2)
        self.box6 = self.canvas.create_rectangle(693, 227, 680, 235, fill="black", outline="black", width=2)
        self.box7 = self.canvas.create_rectangle(710, 227, 697, 235, fill="black", outline="black", width=2)
        self.box8 = self.canvas.create_rectangle(727, 227, 714, 235, fill="black", outline="black", width=2)
        self.box9 = self.canvas.create_rectangle(744, 227, 731, 235, fill="black", outline="black", width=2)
        self.box10 = self.canvas.create_rectangle(761, 227, 748, 235, fill="black", outline="black", width=2)
        
        # Lower boxes
        self.bottom_right_box = self.rounded_rectangle(self.canvas, 860, 420, 1130, 455, 10, fill = "black")
        self.bottom_middle_box = self.rounded_rectangle(self.canvas, 522, 420, 850, 455, 10, fill = "black")
        self.bottom_left_box = self.rounded_rectangle(self.canvas, 244, 420, 512, 455, 10, fill = "black")
    
        # Right side warning indicators
        self.brake_lining_box = self.canvas.create_rectangle(863, 420, 902, 455, fill="black", outline="black", width=0)
        self.anti_lock_box = self.canvas.create_rectangle(908, 420, 947, 455, fill="black", outline="black", width=0)
        self.brake_box = self.canvas.create_rectangle(953, 420, 992, 455, fill="black", outline="black", width=0)
        self.park_brake_box = self.canvas.create_rectangle(998, 420, 1037, 455, fill="black", outline="black", width=0)
        self.oil_box = self.canvas.create_rectangle(1043, 420, 1082, 455, fill="black", outline="black", width=0)
        self.battery_box = self.canvas.create_rectangle(1088, 420, 1127, 455, fill="black", outline="black", width=0)

        # Left side indicators
        self.extra_box1 = self.canvas.create_rectangle(247, 420, 286, 455, fill="black", outline="black", width=0)
        self.extra_box2 = self.canvas.create_rectangle(292, 420, 331, 455, fill="black", outline="black", width=0)
        self.extra_box3 = self.canvas.create_rectangle(337, 420, 376, 455, fill="black", outline="black", width=0)
        self.fog_lights_box = self.canvas.create_rectangle(382, 420, 421, 455, fill="black", outline="black", width=0)
        self.extra_box4 = self.canvas.create_rectangle(427, 420, 466, 455, fill="black", outline="black", width=0)
        self.high_beams_box = self.canvas.create_rectangle(472, 420, 511, 455, fill="black", outline="black", width=0)

        # Right side text labels
        self.brake_lining_text1 = self.canvas.create_text(883, 432, text="BRAKE", fill="white", font=("Arial", 10, "bold"))
        self.brake_lining_text2 = self.canvas.create_text(883, 443, text="LINING", fill="white", font=("Arial", 10, "bold"))
        self.anti_lock_text1 = self.canvas.create_text(927, 432, text=" ANTI-", fill="white", font=("Arial", 10, "bold"))
        self.anti_lock_text2 = self.canvas.create_text(927, 443, text=" LOCK", fill="white", font=("Arial", 10, "bold"))
        self.brake_text = self.canvas.create_text(972, 437, text="BRAKE", fill="white", font=("Arial", 10, "bold"))
        self.park_brake_text = self.canvas.create_text(1018, 438, text=" PARK\nBRAKE", fill="white", font=("Arial", 10, "bold"))
        
        # Icon images
        self.canvas.create_image(1045, 425, anchor="nw", image=self.tank_photo)
        self.canvas.create_image(1093, 429, anchor="nw", image=self.battery_photo)
        self.canvas.create_image(388, 429, anchor="nw", image=self.fog_lights_photo)
        self.canvas.create_image(478, 429, anchor="nw", image=self.high_beams_photo)

    
    def create_needle_polygon(self, center_x, center_y, length, width, angle_deg, has_tail=True, rotate_at_end=False):
        """Create a pentagon-shaped needle polygon that rotates around its base
        
        The needle shape:
        - Rectangle body (4 points)
        - Triangle point at the tip (1 point)
        - Optional tail extending backwards from center
        
        Args:
            has_tail: If True, creates tail behind center. If False, starts at center.
            rotate_at_end: If True, needle rotates about its end point (for mileage gauge)
        """
        angle_rad = math.radians(angle_deg)
        
        # Needle dimensions
        if has_tail:
            tail_length = length * 0.15  # Small tail behind center point
        else:
            tail_length = 0  # No tail, starts at center
            
        base_width = width  # Width of the rectangular body
        point_length = length * 0.95  # Where the triangle point starts (95% = shorter triangle)
        
        # Calculate perpendicular angle for width
        perp_angle = angle_rad + math.pi / 2
        
        if rotate_at_end:
            # Special case: needle rotates about its end point (back end)
            # The "center" is actually at the back of the needle
            
            # Base of rectangle (at rotation point - the back end)
            base_left_x = center_x + base_width/2 * math.cos(perp_angle)
            base_left_y = center_y + base_width/2 * math.sin(perp_angle)
            base_right_x = center_x - base_width/2 * math.cos(perp_angle)
            base_right_y = center_y - base_width/2 * math.sin(perp_angle)
            
            # Where triangle point begins (end of rectangle)
            point_left_x = center_x + point_length * math.cos(angle_rad) + base_width/2 * math.cos(perp_angle)
            point_left_y = center_y + point_length * math.sin(angle_rad) + base_width/2 * math.sin(perp_angle)
            point_right_x = center_x + point_length * math.cos(angle_rad) - base_width/2 * math.cos(perp_angle)
            point_right_y = center_y + point_length * math.sin(angle_rad) - base_width/2 * math.sin(perp_angle)
            
            # Tip of the needle
            tip_x = center_x + length * math.cos(angle_rad)
            tip_y = center_y + length * math.sin(angle_rad)
            
            # Return pentagon: base_left, point_left, tip, point_right, base_right
            return [base_left_x, base_left_y, point_left_x, point_left_y, tip_x, tip_y,
                    point_right_x, point_right_y, base_right_x, base_right_y]
        
        elif has_tail:
            # 5 points for needle with tail: tail-left, tail-right, point-left, tip, point-right
            
            # Tail end (behind center)
            tail_left_x = center_x - tail_length * math.cos(angle_rad) + base_width/2 * math.cos(perp_angle)
            tail_left_y = center_y - tail_length * math.sin(angle_rad) + base_width/2 * math.sin(perp_angle)
            tail_right_x = center_x - tail_length * math.cos(angle_rad) - base_width/2 * math.cos(perp_angle)
            tail_right_y = center_y - tail_length * math.sin(angle_rad) - base_width/2 * math.sin(perp_angle)
            
            # Where triangle point begins (end of rectangle)
            point_left_x = center_x + point_length * math.cos(angle_rad) + base_width/2 * math.cos(perp_angle)
            point_left_y = center_y + point_length * math.sin(angle_rad) + base_width/2 * math.sin(perp_angle)
            point_right_x = center_x + point_length * math.cos(angle_rad) - base_width/2 * math.cos(perp_angle)
            point_right_y = center_y + point_length * math.sin(angle_rad) - base_width/2 * math.sin(perp_angle)
            
            # Tip of the needle
            tip_x = center_x + length * math.cos(angle_rad)
            tip_y = center_y + length * math.sin(angle_rad)
            
            # Return pentagon: tail_left, point_left, tip, point_right, tail_right
            return [tail_left_x, tail_left_y, point_left_x, point_left_y, tip_x, tip_y, 
                    point_right_x, point_right_y, tail_right_x, tail_right_y]
        else:
            # 5 points for needle without tail: base-left, base-right, point-right, tip, point-left
            
            # Base of rectangle (at center)
            base_left_x = center_x + base_width/2 * math.cos(perp_angle)
            base_left_y = center_y + base_width/2 * math.sin(perp_angle)
            base_right_x = center_x - base_width/2 * math.cos(perp_angle)
            base_right_y = center_y - base_width/2 * math.sin(perp_angle)
            
            # Where triangle point begins (end of rectangle)
            point_left_x = center_x + point_length * math.cos(angle_rad) + base_width/2 * math.cos(perp_angle)
            point_left_y = center_y + point_length * math.sin(angle_rad) + base_width/2 * math.sin(perp_angle)
            point_right_x = center_x + point_length * math.cos(angle_rad) - base_width/2 * math.cos(perp_angle)
            point_right_y = center_y + point_length * math.sin(angle_rad) - base_width/2 * math.sin(perp_angle)
            
            # Tip of the needle
            tip_x = center_x + length * math.cos(angle_rad)
            tip_y = center_y + length * math.sin(angle_rad)
            
            # Return pentagon: base_left, point_left, tip, point_right, base_right
            return [base_left_x, base_left_y, point_left_x, point_left_y, tip_x, tip_y,
                    point_right_x, point_right_y, base_right_x, base_right_y]
    
    def create_needles(self):
        """Create needle objects once - called ONCE in __init__"""
        base_needle_width = max(6, int(8 * self.scale_factor))
        
        self.rpm_block = self.canvas.create_oval(861, 345, 1058.75, 236, fill="black", outline="black", width=2)
        
        self.blockbox1 = self.canvas.create_rectangle(610, 174, 765, 200, fill="#212123", outline="#212123", width=2)

        self.blockbox2 = self.canvas.create_rectangle(610, 360, 765, 400, fill="#212123", outline="#212123", width=2)

        # Create center caps FIRST (so they're below the needles)
        cap_radius = 15
        cap_width = 2
        
        self.center_cap_one = self.canvas.create_oval(
            self.speed_center_x - cap_radius, self.speed_center_y - cap_radius,
            self.speed_center_x + cap_radius, self.speed_center_y + cap_radius,
            fill="#333333", outline="#333333", width=cap_width
        )
        
        self.center_cap_two = self.canvas.create_oval(
            self.rpm_center_x - cap_radius, self.rpm_center_y - cap_radius,
            self.rpm_center_x + cap_radius, self.rpm_center_y + cap_radius,
            fill="#333333", outline="#333333", width=cap_width
        )
        
        # NOW create needles (they will appear on top of center caps)
        
        # Create mileage needle as polygon (rotates at end point, no tail)
        initial_points = self.create_needle_polygon(
            self.mileage_center_x, self.mileage_center_y,
            self.mileage_radius, base_needle_width * 0.5, 0, has_tail=False, rotate_at_end=True
        )
        self.mileage_needle = self.canvas.create_polygon(
            initial_points,
            fill="white",
            outline="white",
            smooth=False
        )
        
        # Create speed needle as polygon (with tail)
        initial_points = self.create_needle_polygon(
            self.speed_center_x, self.speed_center_y,
            self.speed_radius, base_needle_width, 0, has_tail=True
        )
        self.speed_needle = self.canvas.create_polygon(
            initial_points,
            fill="white",
            outline="white",
            smooth=False
        )

        # Create RPM needle as polygon (with tail)
        initial_points = self.create_needle_polygon(
            self.rpm_center_x, self.rpm_center_y,
            self.rpm_radius, base_needle_width, 0, has_tail=True
        )
        self.rpm_needle = self.canvas.create_polygon(
            initial_points,
            fill="white",
            outline="white",
            smooth=False
        )

        # Create oil temp needle as polygon (NO tail - just pointed needle)
        initial_points = self.create_needle_polygon(
            self.oil_temp_center_x, self.oil_temp_center_y,
            self.oil_temp_radius, base_needle_width * 0.7, 0, has_tail=False
        )
        self.oil_temp_needle = self.canvas.create_polygon(
            initial_points,
            fill="white",
            outline="white",
            smooth=False
        )

        # Create fuel level needle as polygon (NO tail - just pointed needle)
        initial_points = self.create_needle_polygon(
            self.fuel_level_center_x, self.fuel_level_center_y,
            self.fuel_level_radius, base_needle_width * 0.7, 0, has_tail=False
        )
        self.fuel_level_needle = self.canvas.create_polygon(
            initial_points,
            fill="white",
            outline="white",
            smooth=False
        )
        
        # Create turn signal arrows (will update colors)
        self.left_blinker = self.canvas.create_polygon(
            647, 256, 632, 256, 632, 251, 618, 261, 632, 271, 632, 266, 647, 266,
            fill="black", outline="white", width=1
        )
        
        self.right_blinker = self.canvas.create_polygon(
            725, 256, 740, 256, 740, 251, 754, 261, 740, 271, 740, 266, 725, 266,
            fill="black", outline="white", width=1
        )
    
    def update_needles(self):
        """Update needle positions using coords() - MUCH faster than delete/create"""
        # Apply smoothing
        smoothing = 0.15
        self.rpm_display += (self.rpm - self.rpm_display) * smoothing
        self.speed_display += (self.speed - self.speed_display) * smoothing
        self.oil_temp_display += (self.oil_temp - self.oil_temp_display) * smoothing
        
        # Update fuel level - choose between trip-based or UDP-based
        if self.use_trip_for_fuel:
            # Trip-based fuel consumption
            trip_miles = self.trip_odometer.current_miles
            
            # Calculate fuel level inversely proportional to trip miles
            if trip_miles >= self.max_trip_miles:
                target_fuel = 0.0
            else:
                target_fuel = self.fuel_level_max_value * (1.0 - (trip_miles / self.max_trip_miles))
            
            self.fuel_level_display += (target_fuel - self.fuel_level_display) * smoothing
        else:
            # Use UDP fuel level value
            self.fuel_level_display += (self.fuel_level - self.fuel_level_display) * smoothing
        
        # Calculate mileage display value
        target_mileage = self.mileage_min_value + (self.speed_display / self.speed_max_value) * (self.mileage_max_value - self.mileage_min_value)
        self.mileage_display += (target_mileage - self.mileage_display) * smoothing
        
        # Calculate angles
        speed_angle = self.value_to_angle(
            self.speed_display, 0, self.speed_max_value,
            self.speed_min_angle, self.speed_max_angle
        )
        
        rpm_angle = self.value_to_angle(
            self.rpm_display, 0, self.rpm_max_value,
            self.rpm_min_angle, self.rpm_max_angle
        )
        
        oil_temp_angle = self.value_to_angle(
            self.oil_temp_display, 235, self.oil_temp_max_value,
            self.oil_temp_min_angle, self.oil_temp_max_angle
        )

        fuel_level_angle = self.value_to_angle(
            self.fuel_level_display, 0, self.fuel_level_max_value,
            self.fuel_level_min_angle, self.fuel_level_max_angle
        )
        
        mileage_angle = self.value_to_angle(
            self.mileage_display, self.mileage_min_value, self.mileage_max_value,
            self.mileage_min_angle, self.mileage_max_angle
        )

        # Update needle polygons with new angles
        base_needle_width = max(6, int(8 * self.scale_factor))
        
        # Speed needle (with tail)
        speed_points = self.create_needle_polygon(
            self.speed_center_x, self.speed_center_y,
            self.speed_radius, base_needle_width, speed_angle, has_tail=True
        )
        self.canvas.coords(self.speed_needle, *speed_points)
        
        # RPM needle (with tail)
        rpm_points = self.create_needle_polygon(
            self.rpm_center_x, self.rpm_center_y,
            self.rpm_radius, base_needle_width, rpm_angle, has_tail=True
        )
        self.canvas.coords(self.rpm_needle, *rpm_points)
        
        # Oil temp needle (NO tail)
        oil_temp_points = self.create_needle_polygon(
            self.oil_temp_center_x, self.oil_temp_center_y,
            self.oil_temp_radius, base_needle_width * 0.7, oil_temp_angle, has_tail=False
        )
        self.canvas.coords(self.oil_temp_needle, *oil_temp_points)
        
        # Fuel level needle (NO tail)
        fuel_level_points = self.create_needle_polygon(
            self.fuel_level_center_x, self.fuel_level_center_y,
            self.fuel_level_radius, base_needle_width * 0.7, fuel_level_angle, has_tail=False
        )
        self.canvas.coords(self.fuel_level_needle, *fuel_level_points)
        
        # Mileage needle (rotates at end point, no tail)
        mileage_points = self.create_needle_polygon(
            self.mileage_center_x, self.mileage_center_y,
            self.mileage_radius, base_needle_width * 0.5, mileage_angle, has_tail=False, rotate_at_end=True
        )
        self.canvas.coords(self.mileage_needle, *mileage_points)
    
    def update_turn_signals(self):
        """Update turn signal colors - using itemconfig instead of recreating"""
        # Update blink state
        self.blink_counter += 1
        if self.blink_counter >= 15:
            self.blink_state = not self.blink_state
            self.blink_counter = 0
        
        # Update colors using itemconfig - MUCH faster than delete/create
        left_color = "green" if (self.left_turn and self.blink_state) else "black"
        right_color = "green" if (self.right_turn and self.blink_state) else "black"
        
        self.canvas.itemconfig(self.left_blinker, fill=left_color)
        self.canvas.itemconfig(self.right_blinker, fill=right_color)
    
    def update_lower_boxes(self):
        """Update lower box indicator colors based on state"""
        # Right side indicators
        if self.brake_lining:
            self.canvas.itemconfig(self.brake_lining_box, fill="red")
        else:
            self.canvas.itemconfig(self.brake_lining_box, fill="black")
            
        if self.anti_lock:
            self.canvas.itemconfig(self.anti_lock_box, fill="red")
        else:
            self.canvas.itemconfig(self.anti_lock_box, fill="black")
            
        if self.brake:
            self.canvas.itemconfig(self.brake_box, fill="red")
        else:
            self.canvas.itemconfig(self.brake_box, fill="black")
            
        if self.park_brake:
            self.canvas.itemconfig(self.park_brake_box, fill="red")
        else:
            self.canvas.itemconfig(self.park_brake_box, fill="black")
            
        if self.oil:
            self.canvas.itemconfig(self.oil_box, fill="red")
        else:
            self.canvas.itemconfig(self.oil_box, fill="black")
            
        if self.battery:
            self.canvas.itemconfig(self.battery_box, fill="red")
        else:
            self.canvas.itemconfig(self.battery_box, fill="black")
        
        # Left side indicators
        if self.fog_lights:
            self.canvas.itemconfig(self.fog_lights_box, fill="green")
        else:
            self.canvas.itemconfig(self.fog_lights_box, fill="black")
            
        if self.high_beams:
            self.canvas.itemconfig(self.high_beams_box, fill="blue")
        else:
            self.canvas.itemconfig(self.high_beams_box, fill="black")

    def load_odometer(self):
        """Load the regular odometer value from file"""
        try:
            with open("odometer.txt", "r") as f:
                miles = float(f.read().strip())
                self.odometer.set_miles(miles)
                print(f"Loaded odometer: {miles:.1f} miles")
                self.update_mileage_boxes(miles)
        except FileNotFoundError:
            print("No saved odometer data, starting at 0")
            self.odometer.set_miles(0)
        except Exception as e:
            print(f"Error loading odometer: {e}")
            self.odometer.set_miles(0)
    
    def save_odometer(self):
        """Save the regular odometer value to file"""
        try:
            with open("odometer.txt", "w") as f:
                f.write(str(self.odometer.current_miles))
            print(f"Saved odometer: {self.odometer.current_miles:.1f} miles")
        except Exception as e:
            print(f"Error saving odometer: {e}")

    def update_mileage_boxes(self, miles):
        """Update the colored mileage indicator boxes based on odometer miles"""
        # Reset all boxes to black first
        self.canvas.itemconfig(self.box2, fill="black")
        self.canvas.itemconfig(self.box3, fill="black")
        self.canvas.itemconfig(self.box4, fill="black")
        self.canvas.itemconfig(self.box5, fill="black")
        self.canvas.itemconfig(self.box6, fill="black")
        self.canvas.itemconfig(self.box7, fill="black")
        self.canvas.itemconfig(self.box8, fill="black")
        self.canvas.itemconfig(self.box9, fill="black")
        self.canvas.itemconfig(self.box10, fill="black")
        
        # Light up boxes progressively based on mileage
        if miles >= 1000:
            self.canvas.itemconfig(self.box2, fill="green")
        if miles >= 2000:
            self.canvas.itemconfig(self.box3, fill="green")
        if miles >= 3000:
            self.canvas.itemconfig(self.box4, fill="green")
        if miles >= 4000:
            self.canvas.itemconfig(self.box5, fill="green")
        if miles >= 5000:
            self.canvas.itemconfig(self.box6, fill="green")
        if miles >= 6000:
            self.canvas.itemconfig(self.box7, fill="yellow")
        if miles >= 7000:
            self.canvas.itemconfig(self.box8, fill="red")
        if miles >= 8000:
            self.canvas.itemconfig(self.box9, fill="red")
        if miles >= 9000:
            self.canvas.itemconfig(self.box10, fill="red")
    
    def update_display(self):
        """Main update loop - only updates things that CHANGE"""
        if not self.running:
            return
        
        # Update only dynamic elements
        self.update_needles()
        self.update_turn_signals()
        self.update_lower_boxes()
        
        # Update mileage boxes based on current odometer reading
        self.update_mileage_boxes(self.odometer.current_miles)
        
        # Update odometer animation
        self.odometer.update_animation()
        self.trip_odometer.update_animation()
        
        # Auto-increment both odometers based on speed
        if self.speed > 0:
            # Convert speed (mph) to miles per frame
            # 30 FPS, so 1 frame = 1/30 second = 1/108000 hour
            miles_per_frame = self.speed / 38000
            self.odometer.increment(miles_per_frame)
            self.trip_odometer.increment(miles_per_frame)
        
        # Schedule next update (30 FPS)
        self.root.after(33, self.update_display)
    
    def on_close(self):
        self.running = False
        self.save_odometer()  # Save odometer on exit
        self.sock.close()
        self.root.destroy()
    
    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    print("Starting optimized dashboard...")
    print("Listening for telemetry on UDP port 5005")
    print("Using coords() instead of delete/create for better performance")
    
    dashboard = Dashboard(listen_port=5005)
    dashboard.run()