# CD 70 hub-motor controller firmware
#   make          build firmware (needs arm-none-eabi-gcc)
#   make check    compile-only check with clang (no link), useful without the GNU toolchain
#   make test     build and run host unit tests
#   make sim      closed-loop simulation (firmware control code + motor/vehicle model)
#   make hosttest run the real main.c against a fake hardware layer
#   make params   regenerate src/params_default.h from the design data

CC      = arm-none-eabi-gcc
OBJCOPY = arm-none-eabi-objcopy
SIZE    = arm-none-eabi-size
CPU     = -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard
INC     = -Isrc -Ivendor/cmsis_device_g4/Include -Ivendor/cmsis_core/CMSIS/Core/Include
DEFS    = -DSTM32G431xx
CFLAGS  = $(CPU) $(INC) $(DEFS) -std=c11 -O2 -g -Wall -Wextra -Wshadow -Wdouble-promotion \
          -fno-math-errno -ffunction-sections -fdata-sections -fno-common -ffreestanding
LDFLAGS = $(CPU) -T linker/stm32g431cb.ld -nostdlib -Wl,--gc-sections -Wl,-Map=build/fw.map -lgcc
SRC     = src/startup.c src/main.c src/hw.c src/foc.c src/hall.c src/vehicle.c src/store.c src/ctrl.c src/learn.c src/ntc.c src/pack.c
OBJ     = $(SRC:src/%.c=build/%.o)

all: build/fw.elf

build/%.o: src/%.c $(wildcard src/*.h) | build
	$(CC) $(CFLAGS) -c $< -o $@

build/fw.elf: $(OBJ) linker/stm32g431cb.ld
	$(CC) $(OBJ) $(LDFLAGS) -o $@
	$(OBJCOPY) -O binary $@ build/fw.bin
	$(OBJCOPY) -O ihex $@ build/fw.hex
	$(SIZE) $@

check: | build
	@for f in $(SRC); do \
	  clang --target=thumbv7em-none-eabihf -mcpu=cortex-m4 -mfpu=fpv4-sp-d16 -mfloat-abi=hard \
	    $(INC) $(DEFS) -std=c11 -O2 -Wall -Wextra -Wshadow -Wdouble-promotion -ffreestanding -fno-math-errno \
	    -c $$f -o build/check_$$(basename $$f .c).o || exit 1; done
	@echo "clang compile check: OK"

test: | build
	clang -std=c11 -Wall -Wextra -O1 -g -fsanitize=address,undefined test/test_main.c \
	  src/foc.c src/hall.c src/vehicle.c src/ctrl.c src/learn.c src/ntc.c src/pack.c -lm -o build/host_tests
	./build/host_tests

sim: | build
	clang -std=c11 -O2 -Wall -Wextra -Wno-unused-parameter test/sim_plant.c src/foc.c src/hall.c src/vehicle.c src/ctrl.c src/learn.c src/pack.c -lm -o build/sim_plant
	./build/sim_plant

# the REAL main.c (supervisor, CLI, fault latches, flash use) against a fake hardware layer
hosttest: | build
	clang -std=c11 -Wall -Wextra -Wno-unused-parameter -O1 -g -fsanitize=address,undefined -Itest/host_main -Isrc \
	  -Dmain=fw_main '-DFW_FOREVER=while (host_keep_running())' -include test/host_main/host.h \
	  src/main.c test/host_main/fake_hw.c src/foc.c src/hall.c src/vehicle.c \
	  src/store.c src/ctrl.c src/learn.c src/ntc.c src/pack.c -lm -o build/host_main
	@for s in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do ./build/host_main $$s || exit 1; done

params:
	../.venv/bin/python tools/gen_params.py

build:
	mkdir -p build

clean:
	rm -rf build

.PHONY: all check test sim hosttest params clean
