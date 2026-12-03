import tkinter as tk

class PedalGUI:
    def __init__(self, engine):
        self.engine = engine

        self.throttle = False
        self.brake = False

        self.root = tk.Tk()
        self.root.title("Pedals")

        self.gas_img = tk.PhotoImage(file="gas_pedal.png")
        self.brake_img = tk.PhotoImage(file="brake_pedal.png")

        self.gas = tk.Button(self.root, image=self.gas_img, borderwidth=0)
        self.brake = tk.Button(self.root, image=self.brake_img, borderwidth=0)

        self.gas.grid(row=0, column=0, padx=30)
        self.brake.grid(row=0, column=1, padx=30)

        self.gas.bind("<ButtonPress-1>", lambda e: self.set_throttle(True))
        self.gas.bind("<ButtonRelease-1>", lambda e: self.set_throttle(False))
        self.gas.bind("<Leave>", lambda e: self.set_throttle(False))

        self.brake.bind("<ButtonPress-1>", lambda e: self.set_brake(True))
        self.brake.bind("<ButtonRelease-1>", lambda e: self.set_brake(False))
        self.brake.bind("<Leave>", lambda e: self.set_brake(False))

    def set_throttle(self, value: bool):
        self.throttle = value
        self.engine.set_inputs(self.throttle, self.brake)

    def set_brake(self, value: bool):
        self.brake = value
        self.engine.set_inputs(self.throttle, self.brake)

    def run(self):
        self.root.mainloop()


