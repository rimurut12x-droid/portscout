#include <poll.h>
#include <sys/socket.h>
#include <time.h>
int main(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    int s = socket(2, 1, 0);
    struct pollfd p = { s, POLLIN, 0 };
    return poll(&p, 1, 0);
}
