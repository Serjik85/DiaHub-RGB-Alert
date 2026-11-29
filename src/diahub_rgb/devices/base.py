from abc import ABC, abstractmethod

HSV = tuple[int, int, int]


class RGBDevice(ABC):
    led_count: int
    identity: dict

    @abstractmethod
    def read_led(self, index: int) -> HSV: ...

    @abstractmethod
    def set_led(self, index: int, hsv: HSV) -> None: ...

    def snapshot(self) -> list[HSV]:
        return [self.read_led(i) for i in range(self.led_count)]

    def paint(self, hsv: HSV) -> None:
        for index in range(self.led_count):
            self.set_led(index, hsv)

    def restore(self, colors: list[HSV]) -> None:
        if len(colors) != self.led_count:
            raise ValueError("Snapshot LED count mismatch")
        for index, hsv in enumerate(colors):
            self.set_led(index, hsv)
        if self.snapshot() != colors:
            raise RuntimeError("RGB restoration could not be verified")

    @abstractmethod
    def close(self) -> None: ...
