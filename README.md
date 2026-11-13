## IOT-Development-Project
I want to develop an IOT based lighting system that allows users to control multiple RGB lights in their room, for example LED strips that are behind monitors, desks, shelves and other areas. I thought this would be interesting to do because RGB light are aesthetically pleasing and allows a user to customise their room to suit their preference. 

Most RGB lighting, however is configured manually, instead we can use automated systems to adjust the lighting brightness and settings depending on the time of day, brightness reflected from their screen and other activities the user could be doing.

The system will use a Raspberry Pi 5 to communicate with different sensots an dcontrol the RGB lighting. A dashboard will also allow users to manually control their lights, adjust brightness and select colours 

The backend will be developed using Python and FastAPI, with an SQLite database used to store information on sensor readings and other relevant data 

## Possible Sensors 

**Ambient light sensors (BH1750):** Measures how bright or dark the room is.
Status: Ordered through Amazon, should be delivered this weekend.

**Montion Sensors (PIR):** Detects movement in a room or designated area
Status: Needs to be ordered

**Real time clock (DS321):** Keeps track of time and date. 
Status: Ordered through Amazon, should be delivered this weekend.
