package org.wpilib.networktables;

import runner.RunLeds;

public class StringPublisher {
  private final String name;

  StringPublisher(String name) {
    this.name = name;
  }

  public void set(String value) {
    RunLeds.sent.add(name + "=" + value);
  }
}
