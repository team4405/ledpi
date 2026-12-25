# Run the same pattern files in the browser and on the LED Pi

Students write only patterns, in plain Python that knows nothing about the hardware or the network. The simulator runs real Python in the browser, using the same pattern files and the same engine as the LED Pi. A new student needs only a web page, and what they see should closely match the robot. Existing simulators such as Wokwi don't run a Raspberry Pi 4, and rewriting patterns in JavaScript for the browser would let the two versions drift apart.

## Consequences

- Patterns and the engine can't use Python packages that don't run in a browser. Hardware and network code stays outside both.
- The limits are part of the engine, not the patterns. A student can't remove them, and the simulator shows the strip dimming just as the robot would.
- The Python runtime for the browser is stored in the repo, because there is no internet in the pit.
- The simulator can't find wiring, power or connection problems. Only a bench test can.
