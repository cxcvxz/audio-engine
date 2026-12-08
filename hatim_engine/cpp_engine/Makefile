CXX = g++
CXXFLAGS = -O3 -std=c++17 -march=native -Wall -Wextra -fPIC
INCLUDES = -Iinclude -I/usr/include
LIBS = -lsndfile -lfftw3f -lfann -lm

TARGET = halo_upmix_cpp
SHARED_LIB = libhalo_upmix_native.so

SRC_MAIN = src/main.cpp
SRC_API = src/halo_native_api.cpp

all: $(TARGET) $(SHARED_LIB)

$(TARGET): $(SRC_MAIN)
	$(CXX) $(CXXFLAGS) $(INCLUDES) $(SRC_MAIN) -o $(TARGET) $(LIBS)
	@echo "[+] Compiled MVVM standalone binary: $(TARGET)"

$(SHARED_LIB): $(SRC_API)
	$(CXX) $(CXXFLAGS) -shared $(INCLUDES) $(SRC_API) -o $(SHARED_LIB) $(LIBS)
	@echo "[+] Compiled MVVM native shared object: $(SHARED_LIB)"

clean:
	rm -f $(TARGET) $(SHARED_LIB) *.o

.PHONY: all clean
