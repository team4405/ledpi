package org.wpilib.math.filter;

import runner.RunLeds;

/** Says true only after it has been given true for some time, like the real one. */
public class Debouncer {
  private final double debounceTime;
  private double lastFalse = RunLeds.seconds;

  public Debouncer(double debounceTime) {
    this.debounceTime = debounceTime;
  }

  public boolean calculate(boolean input) {
    if (!input) {
      lastFalse = RunLeds.seconds;
    }
    return input && RunLeds.seconds - lastFalse >= debounceTime;
  }
}
