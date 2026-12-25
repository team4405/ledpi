package org.wpilib.networktables;

public class NetworkTableInstance {
  public static NetworkTableInstance getDefault() {
    return new NetworkTableInstance();
  }

  public StringTopic getStringTopic(String name) {
    return new StringTopic(name);
  }
}
