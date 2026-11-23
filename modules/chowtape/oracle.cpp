// GPL-3.0-only. Run the author's untouched STNModel.h/.cpp and RTNeural.
// Host-only reference: stdin supplies five doubles; stdout is one delta.
#include "STNModel.h"
#include <fstream>
#include <iostream>
#include <iomanip>
int main(int argc, char** argv) {
    if (argc != 3) return 2;
    std::ifstream file(argv[1]);
    nlohmann::json models;
    file >> models;
    STNSpace::STNModel model;
    model.loadModel(models.at(argv[2]));
    alignas(64) double x[5];
    std::cout << std::setprecision(17);
    while (std::cin >> x[0] >> x[1] >> x[2] >> x[3] >> x[4])
        std::cout << model.forward(x) << '\n';
}
