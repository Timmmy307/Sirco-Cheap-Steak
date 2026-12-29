CXX ?= g++
CXXFLAGS ?= -O3 -std=c++17 -pthread -Wall -Wextra -Wpedantic
all: sirco-cheap-steak
sirco-cheap-steak: engine.cpp
	$(CXX) $(CXXFLAGS) engine.cpp -o sirco-cheap-steak
clean:
	rm -f sirco-cheap-steak sirco-candidate
.PHONY: all clean

candidate: sirco-candidate
sirco-candidate: engine_candidate.cpp learned_weights.hpp
	$(CXX) $(CXXFLAGS) engine_candidate.cpp -o sirco-candidate
.PHONY: candidate
