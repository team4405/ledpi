package org.wpilib.networktables;

public class StringTopic {
  private final String name;

  StringTopic(String name) {
    this.name = name;
  }

  public StringPublisher publish() {
    return new StringPublisher(name);
  }
}
