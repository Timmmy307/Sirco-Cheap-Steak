CXX ?= g++
CXXFLAGS ?= -O3 -std=c++17 -pthread -Wall -Wextra -Wpedantic
ENGINE_DIR := src/engine
BUILD_DIR := build

.PHONY: all candidate clean
all: $(BUILD_DIR)/sirco-cheap-steak

$(BUILD_DIR):
	mkdir -p $@

$(BUILD_DIR)/sirco-cheap-steak: $(ENGINE_DIR)/engine.cpp | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

candidate: $(BUILD_DIR)/sirco-candidate

$(BUILD_DIR)/sirco-candidate: $(ENGINE_DIR)/engine_candidate.cpp $(ENGINE_DIR)/learned_weights.hpp | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

clean:
	rm -f $(BUILD_DIR)/sirco-cheap-steak $(BUILD_DIR)/sirco-candidate
