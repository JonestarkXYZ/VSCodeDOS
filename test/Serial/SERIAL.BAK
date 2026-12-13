#include <stdio.h>
#include <conio.h>
#include <dos.h>

// Define base addresses for common COM ports
#define COM1_BASE 0x3F8
#define COM2_BASE 0x2F8
#define COM3_BASE 0x3E8
#define COM4_BASE 0x2E8

#define STATUS_REG 5    // Status register (read)
#define DATA_REG 0      // Data register (write)
#define TX_READY 0x20   // Bit 5 indicates transmitter is ready

// Array of COM port base addresses
int com_ports[] = {COM1_BASE, COM2_BASE, COM3_BASE, COM4_BASE};
const char *com_names[] = {"COM1", "COM2", "COM3", "COM4"};

// Function to check if a port is ready
int is_port_ready(int base_addr) {
    int status = inportb(base_addr + STATUS_REG);
    return (status != 0 && status != 0xFF);
}

// Function to initialize the port
void init_serial(int base_addr) {
    outportb(base_addr + 1, 0x00); // Disable interrupts
    outportb(base_addr + 3, 0x80); // Set baud rate divisors
    outportb(base_addr + 0, 0x03); // Baud rate low byte for 9600 bps
    outportb(base_addr + 1, 0x00); // Baud rate high byte
    outportb(base_addr + 3, 0x03); // 8 data bits, no parity, 1 stop bit
    outportb(base_addr + 2, 0xC7); // Enable FIFO, clear buffers
    outportb(base_addr + 4, 0x0B); // Enable RTS/DSR
}

// Function to send a string to the port
void send_text(int base_addr, const char *text) {
    while (*text) {
        while (!(inportb(base_addr + STATUS_REG) & TX_READY));
        outportb(base_addr + DATA_REG, *text);
        text++;
    }
}

void main() {
    int selected_port = -1;

    printf("Detecting available COM ports...\n");
    for (int i = 0; i < 4; i++) {
        if (is_port_ready(com_ports[i])) {
            printf("%s is available.\n", com_names[i]);
        } else {
            printf("%s is not available.\n", com_names[i]);
        }
    }

    printf("Select a COM port (1-4): ");
    char choice = getch(); // Get user input
    printf("%c\n", choice);

    if (choice >= '1' && choice <= '4') {
        selected_port = com_ports[choice - '1'];
    } else {
        printf("Invalid selection. Exiting...\n");
        return;
    }

    printf("Initializing %s...\n", com_names[choice - '1']);
    init_serial(selected_port);

    printf("Sending text...\n");
    send_text(selected_port, "Hello from selected COM port!\r\n");

    printf("Message sent. Press any key to exit...\n");
    getch(); // Pause to see the output
}
