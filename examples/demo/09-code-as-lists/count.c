#include <stdio.h>
#include <stdlib.h>

struct counter {
    int value;
    int step;
};

/* Goes one step further. */
static void advance(struct counter *one) {
    one->value += one->step;
}

int main(int argc, char **argv) {
    struct counter one = {0, argc > 1 ? atoi(argv[1]) : 2};

    for (int round = 0; round < 5; round++) {
        advance(&one);
        if (one.value % 4 == 0) {
            printf("%d can be shared by four\n", one.value);
        } else {
            printf("%d\n", one.value);
        }
    }
    return 0;
}
