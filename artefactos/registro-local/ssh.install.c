#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/*
 * BL-13 safe behavior simulator.
 * Writes only a synthetic fixture beneath a fresh /tmp directory, copies it
 * locally, and prints a reserved .invalid URL as a simulated exfiltration
 * indicator. It has no networking, persistence, privilege, or shell code.
 */
int main(void)
{
    char directory[] = "/tmp/.bl13-sim-XXXXXX";
    if (mkdtemp(directory) == NULL) {
        perror("mkdtemp");
        return 1;
    }

    char source[256];
    char copy[256];
    if (snprintf(source, sizeof source, "%s/registro-ficticio.log", directory) >= (int)sizeof source ||
        snprintf(copy, sizeof copy, "%s/copia.log", directory) >= (int)sizeof copy) {
        fputs("Ruta temporal demasiado larga\n", stderr);
        return 1;
    }

    static const char fixture[] =
        "Banco Litoral / BL-13 / REGISTRO SINTETICO\n"
        "No contiene datos de personas ni credenciales.\n";

    FILE *input = fopen(source, "wx");
    if (input == NULL) {
        perror("crear señuelo sintético");
        return 1;
    }
    int failed = fwrite(fixture, 1, sizeof fixture - 1, input) != sizeof fixture - 1;
    failed |= fclose(input) != 0;
    if (failed) {
        fputs("No se pudo escribir el señuelo sintético\n", stderr);
        return 1;
    }

    input = fopen(source, "rb");
    FILE *output = fopen(copy, "wx");
    if (input == NULL || output == NULL) {
        perror("abrir archivos de simulación");
        if (input != NULL) fclose(input);
        if (output != NULL) fclose(output);
        return 1;
    }
    char buffer[256];
    size_t count;
    while ((count = fread(buffer, 1, sizeof buffer, input)) > 0) {
        if (fwrite(buffer, 1, count, output) != count) {
            failed = 1;
            break;
        }
    }
    failed |= ferror(input) != 0;
    failed |= fclose(input) != 0;
    failed |= fclose(output) != 0;
    if (failed) {
        fputs("No se pudo completar la copia local\n", stderr);
        return 1;
    }

    printf("CARPETA_OCULTA_CREADA %s\n", directory);
    printf("ARCHIVO_SINTETICO_COPIADO origen=registro-ficticio.log destino=copia.log\n");
    printf("ENVIO_SIMULADO destino=https://receptor-bl13.invalid/recepcion red=no\n");
    return 0;
}
