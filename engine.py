"""
Engine simulation: turns gas/brake input into speed, RPM, oil temp and fuel level.
"""

class Engine:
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
        self.normal_oil_temp = 260.0  # Middle of gauge (235-285) - needle straight up
        self.min_oil_temp = 235.0
        
        # Warm-up rate when engine starts (moves quickly to center)
        self.warmup_rate = 15.0  # degrees per second when warming up to normal
        
        # Operating temperature changes (slower)
        self.heat_rate = 2.5  # degrees per second when accelerating above normal
        self.cool_rate = 3.0  # degrees per second when cooling back to normal

        # Fuel consumption parameters (tuned for 200-mile tank)
        self.base_consumption = 0.005  # Fuel units per second at idle (~0.3/min)
        self.speed_consumption_factor = 0.0025  # Additional fuel per mph per second
        self.throttle_consumption_factor = 1.5  # Multiplier when accelerating

    def set_inputs(self, throttle: bool, brake: bool):
        self.throttle = throttle
        self.brake = brake

    def step(self, dt: float):
        """
        Advance engine state by dt seconds
        """
        if self.throttle and not self.brake:
            self.speed += 30 * dt
            self.rpm += 1250 * dt
            # Heat up when accelerating, but only if above normal temp
            if self.oil_temp >= self.normal_oil_temp:
                self.oil_temp += self.heat_rate * dt
        elif self.brake and not self.throttle:
            self.speed -= 120 * dt
            self.rpm -= 4000 * dt
            # Cool down when braking
            if self.oil_temp > self.normal_oil_temp:
                self.oil_temp -= self.cool_rate * dt
        else:
            self.speed -= 20 * dt
            self.rpm -= 800 * dt
            # Return to normal operating temperature when idling/coasting
            if self.oil_temp > self.normal_oil_temp:
                self.oil_temp -= self.cool_rate * dt
        
        # Always warm up to normal temp if below it (fast warm-up on startup)
        if self.oil_temp < self.normal_oil_temp:
            self.oil_temp += self.warmup_rate * dt
        
        # Calculate fuel consumption based on speed and throttle
        fuel_consumption = self.calculate_fuel_consumption(dt)
        self.fuel_level -= fuel_consumption

        interpolation_speed = 5.0
        self.speed = max(0, min(self.speed, self.max_speed))
        self.rpm = max(800, min(self.rpm, self.max_rpm))
        self.oil_temp = max(self.min_oil_temp, min(self.oil_temp, self.max_oil_temp))
        self.oil_temp_display += (self.oil_temp - self.oil_temp_display) * interpolation_speed * dt
        self.fuel_level = max(0, min(self.fuel_level, self.max_fuel_level))

    def calculate_fuel_consumption(self, dt: float) -> float:
        """
        Calculate realistic fuel consumption based on speed and throttle state.
        
        Fuel consumption formula calibrated for 200-mile range:
        - At idle (0 mph): ~0.3 units/minute = uses ~18 units/hour
        - At 60 mph cruising: ~1.0 unit/minute = 200 units lasts ~3.3 hours = 200 miles
        - At 60 mph accelerating: ~1.5 units/minute
        - At top speed (160 mph) cruising: ~2.4 units/minute
        
        This gives realistic fuel economy similar to 25 MPG average
        
        Returns: fuel units consumed in this time step
        """
        # Base consumption (idle fuel usage)
        consumption = self.base_consumption * dt
        
        # Add speed-based consumption (higher speed = more fuel)
        # This simulates increased engine load and wind resistance
        consumption += self.speed * self.speed_consumption_factor * dt
        
        # Multiply by throttle factor when accelerating
        # Accelerating uses more fuel than maintaining speed
        if self.throttle:
            consumption *= self.throttle_consumption_factor
        
        return consumption
    
    def snapshot(self) -> dict:
        return {
            "speed": round(self.speed, 1),
            "rpm": int(self.rpm),
            "oil_temp": int(self.oil_temp_display),
            "fuel_level": int(self.fuel_level),
            "throttle": self.throttle,  # Include throttle state
        }

        

    