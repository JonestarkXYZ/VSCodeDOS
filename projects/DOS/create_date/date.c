/* Guarda la fecha y hora DOS y permite leerlas antes de cerrar el programa. */
#include <stdio.h>
#include <dos.h>
#include <conio.h>

int main() {
    struct dosdate_t fecha;
    struct dostime_t hora;
    FILE *archivo;

    /* Una sola captura: el archivo y la pantalla muestran los mismos valores. */
    _dos_getdate(&fecha);
    _dos_gettime(&hora);

    /* El lanzador monta la carpeta de este fuente como D:, aunque el cwd sea otro. */
    archivo = fopen("D:\\DATETIME.DAT", "w");
    if (archivo != NULL) {
        fprintf(archivo, "Fecha: %02d/%02d/%04d\n", fecha.day, fecha.month, fecha.year);
        fprintf(archivo, "Hora: %02d:%02d:%02d\n", hora.hour, hora.minute, hora.second);
        fclose(archivo);
    }

    printf("Fecha: %02d/%02d/%04d\n", fecha.day, fecha.month, fecha.year);
    printf("Hora: %02d:%02d:%02d\n", hora.hour, hora.minute, hora.second);
    printf("\n\nPresiona cualquier tecla para terminar.");
    /* El archivo ya esta cerrado; esperar antes de que DOSBox termine la sesion. */
    getch();

    return 0;
}
