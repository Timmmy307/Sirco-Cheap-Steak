CXX ?= g++
CXXFLAGS ?= -O3 -std=c++17 -pthread -Wall -Wextra -Wpedantic
ENGINE_DIR := src/engine
BUILD_DIR := build

.PHONY: all candidate position-candidate clean
all: $(BUILD_DIR)/sirco-cheap-steak

$(BUILD_DIR):
	mkdir -p $@

$(BUILD_DIR)/sirco-cheap-steak: $(ENGINE_DIR)/engine.cpp | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

candidate: $(BUILD_DIR)/sirco-candidate

$(BUILD_DIR)/sirco-candidate: $(ENGINE_DIR)/engine_candidate.cpp $(ENGINE_DIR)/learned_weights.hpp | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

position-candidate: $(BUILD_DIR)/sirco-position-candidate

$(BUILD_DIR)/sirco-position-candidate: $(ENGINE_DIR)/engine.cpp $(ENGINE_DIR)/position_weights.hpp | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -DSIRCO_POSITION_CANDIDATE $< -o $@

clean:
	rm -f $(BUILD_DIR)/sirco-cheap-steak $(BUILD_DIR)/sirco-candidate $(BUILD_DIR)/sirco-position-candidate
