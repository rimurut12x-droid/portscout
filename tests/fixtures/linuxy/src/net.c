#include <sys/socket.h>
int open_sock(void) { return socket(2, 1, 0); }
#if defined(__linux__)
#  define OS "linux"
#elif defined(__APPLE__)
#  define OS "mac"
#else
#  error "Unsupported platform"
#endif
