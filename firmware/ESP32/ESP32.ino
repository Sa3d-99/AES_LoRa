#define SIDE 0
#include <SPI.h>
#include <RF24.h>
#if defined(ARDUINO_ARCH_ESP32)
RF24 radio(21,14);
#else
RF24 radio(7,8);
#endif
const byte a[6]="AIR01",b[6]="AIR02";
void setup(){
 Serial.begin(500000);
#if defined(ARDUINO_ARCH_ESP32)
 SPI.begin(18,34,23,14);
#endif
 if(!radio.begin()){Serial.println("ERROR RADIO");while(1)delay(100);}
 radio.setChannel(76);radio.setDataRate(RF24_1MBPS);radio.setPALevel(RF24_PA_LOW);
 radio.setRetries(7,15);radio.setPayloadSize(32);radio.disableDynamicPayloads();radio.setAutoAck(true);radio.setCRCLength(RF24_CRC_16);
 radio.openWritingPipe(SIDE==0?a:b);radio.openReadingPipe(1,SIDE==0?b:a);
 radio.startListening();Serial.println("READY32");
}
void loop(){
 if(Serial.available()){
  int c=Serial.read();
  if(c=='?')Serial.println("READY32");
  if(c=='B'){
   uint8_t count;
   if(Serial.readBytes((char*)&count,1)!=1 || count<1 || count>12){Serial.println("ERROR BATCH");return;}
   uint8_t batch[12][32];
   if(Serial.readBytes((char*)batch,count*32)!=count*32){Serial.println("ERROR SERIAL");return;}
   bool ok=true;
   radio.stopListening();
   for(uint8_t i=0;i<count;i++){
    bool sent=false;
    for(uint8_t attempt=0;attempt<3 && !sent;attempt++){
     sent=radio.write(batch[i],32);if(!sent)delay(3);
    }
    if(!sent){Serial.print("ERROR RF packet ");Serial.println(i+1);ok=false;break;}
    // Allow the remote MCU to drain its three-packet RX FIFO.
    delayMicroseconds(450);
   }
   radio.startListening();
   if(ok)Serial.println("OK");
  }
 }
 while(radio.available()){
  byte p[32];radio.read(p,32);Serial.println("DATA");Serial.write(p,32);
 }
}
