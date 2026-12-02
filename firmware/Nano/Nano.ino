// AirLink: classic Nano ATmega328P, custom software SPI on D5.
#include <Arduino.h>
const uint8_t CE=9,CSN=10,SCK_PIN=5,MOSI_PIN=11,MISO_PIN=12;
const uint8_t TX_ADDR[5]={'A','I','R','0','2'}, RX_ADDR[5]={'A','I','R','0','1'};
uint8_t spi(uint8_t v){
 uint8_t r=0;
 for(uint8_t i=0;i<8;i++){
  if(v&0x80) PORTB |= _BV(PB3); else PORTB &= ~_BV(PB3); v<<=1;
  PORTD |= _BV(PD5); r=(r<<1)|((PINB & _BV(PB4)) != 0);
  PORTD &= ~_BV(PD5);
 }return r;
}
void selectRadio(){digitalWrite(CSN,LOW);}
void deselectRadio(){digitalWrite(CSN,HIGH);}
uint8_t regRead(uint8_t reg){selectRadio();spi(reg&31);uint8_t v=spi(255);deselectRadio();return v;}
void regWrite(uint8_t reg,uint8_t v){selectRadio();spi(0x20|(reg&31));spi(v);deselectRadio();}
void writeBytes(uint8_t cmd,const uint8_t *p,uint8_t n){selectRadio();spi(cmd);while(n--)spi(*p++);deselectRadio();}
void command(uint8_t cmd){selectRadio();spi(cmd);deselectRadio();}
void listen(){
 digitalWrite(CE,LOW);regWrite(0x02,0x02);regWrite(0x00,0x0F);digitalWrite(CE,HIGH);delayMicroseconds(150);
}
void beginTransmit(){digitalWrite(CE,LOW);regWrite(0x02,0x03);regWrite(0x00,0x0E);delayMicroseconds(150);}
bool transmit(const uint8_t *p){
 regWrite(0x07,0x30);command(0xE1);
 writeBytes(0xA0,p,32);
 digitalWrite(CE,HIGH);delayMicroseconds(15);digitalWrite(CE,LOW);
 unsigned long start=millis();bool ok=false;
 while(millis()-start<100){
  uint8_t status=regRead(0x07);
  if(status&0x30){ok=(status&0x20)!=0;break;}
 }
 regWrite(0x07,0x30);if(!ok)command(0xE1);
 return ok;
}
void setup(){
 Serial.begin(500000);Serial.setTimeout(1000);
 pinMode(CE,OUTPUT);pinMode(CSN,OUTPUT);pinMode(SCK_PIN,OUTPUT);
 pinMode(MOSI_PIN,OUTPUT);pinMode(MISO_PIN,INPUT);
 digitalWrite(CE,LOW);digitalWrite(CSN,HIGH);digitalWrite(SCK_PIN,LOW);
 delay(100);
 regWrite(0x00,0x0C);regWrite(0x01,0x03);regWrite(0x02,0x02);
 regWrite(0x03,0x03);regWrite(0x04,0x7F);regWrite(0x05,76);
 regWrite(0x06,0x02);regWrite(0x1C,0);regWrite(0x1D,0);
 writeBytes(0x20|0x10,TX_ADDR,5);
 writeBytes(0x20|0x0A,TX_ADDR,5);
 writeBytes(0x20|0x0B,RX_ADDR,5);
 regWrite(0x11,32);regWrite(0x12,32);
 command(0xE1);command(0xE2);regWrite(0x07,0x70);
 if(regRead(0x05)!=76||regRead(0x03)!=3){
  while(true){Serial.println(F("ERROR RADIO"));delay(1000);}
 }
 regWrite(0x00,0x0F);delay(5);listen();Serial.println(F("READY32"));
}
void loop(){
 if(Serial.available()){
  int c=Serial.read();
  if(c=='?')Serial.println(F("READY32"));
  if(c=='B'){
   uint8_t count;
   if(Serial.readBytes((char*)&count,1)!=1 || count<1 || count>12){Serial.println("ERROR BATCH");return;}
   uint8_t batch[12][32];
   if(Serial.readBytes((char*)batch,count*32)!=count*32){Serial.println("ERROR SERIAL");return;}
   bool ok=true;beginTransmit();
   
   for(uint8_t i=0;i<count;i++){
    bool sent=false;
    for(uint8_t attempt=0;attempt<3 && !sent;attempt++){
     sent=transmit(batch[i]);if(!sent)delay(3);
    }
    if(!sent){Serial.print(F("ERROR RF packet "));Serial.println(i+1);ok=false;break;}
    // Allow the remote MCU to drain its three-packet RX FIFO.
    delayMicroseconds(450);
   }
   
   listen();if(ok)Serial.println("OK");
  }
 }
 while(!(regRead(0x17)&1)){
  uint8_t p[32];selectRadio();spi(0x61);
  for(uint8_t i=0;i<32;i++)p[i]=spi(255);
  deselectRadio();regWrite(0x07,0x40);
  Serial.println(F("DATA"));Serial.write(p,32);
 }
}
