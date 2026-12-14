#include <sys/epoll.h>
int backend(void) { return epoll_create1(0); }
