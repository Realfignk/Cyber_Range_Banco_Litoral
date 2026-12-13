#define _POSIX_C_SOURCE 200809L

#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>

int main(void)
{
    static const char *const source = "registro-senuelo.log";
    static const char *const copy = ".bl13/registro-senuelo.log";
    unsigned char buffer[4096];
    size_t count;
    size_t total = 0;

    FILE *input = fopen(source, "rb");
    if (input == NULL) {
        perror(source);
        return 1;
    }

    /* El directorio padre lo crea el verificador para cada ejecución. */
    if (mkdir(".bl13", 0755) != 0) {
        perror("mkdir .bl13");
        fclose(input);
        return 1;
    }

    FILE *output = fopen(copy, "wbx");
    if (output == NULL) {
        perror(copy);
        fclose(input);
        return 1;
    }

    int failed = 0;
    while ((count = fread(buffer, 1, sizeof buffer, input)) != 0) {
        if (fwrite(buffer, 1, count, output) != count) {
            failed = 1;
            break;
        }
        total += count;
    }

    failed |= ferror(input) != 0;
    failed |= fclose(input) != 0;
    failed |= fclose(output) != 0;
    if (failed) {
        fputs("FALLO: no se completó la copia del señuelo\n", stderr);
        unlink(copy);
        return 1;
    }

    const char *const marker = ".bl13/marcador";
    FILE *signal = fopen(marker, "wx");
    if (signal == NULL) {
        perror(marker);
        return 1;
    }
    if (fclose(signal) != 0) {
        unlink(marker);
        return 1;
    }

    printf("CARPETA_CREADA .bl13\n");
    printf("COPIA_OBSERVADA origen=%s destino=%s bytes=%zu\n", source, copy, total);
    printf("ENVIO_SIMULADO destino=https://receptor-bl13.invalid/recepcion bytes=%zu red=no\n", total);
    printf("MARCADOR_CREADO %s\n", marker);
    return 0;
}
