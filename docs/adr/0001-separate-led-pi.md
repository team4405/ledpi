# Run the LEDs from their own Raspberry Pi

The Systemcore can drive LEDs itself, and a CTRE CANdle puts the controller and power supply in one box. We keep a separate LED Pi instead. It lets a small group of students own the LEDs in Python without touching the robot code, and it keeps LED problems away from the rest of the robot.

## Considered options

- **CANdle:** simpler wiring and no Pi to start up. This is our backup if the LED Pi can't connect every time in the restart test.
- **Systemcore port:** no extra computer, but the pattern code would be Java.
- **Sharing a vision computer:** rejected, because a problem with the LEDs could take the cameras down.

## Consequences

- The LED Pi has to start and connect by itself every time, so the bench test includes repeated restarts.
