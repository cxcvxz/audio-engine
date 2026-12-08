#include "viewmodels/UpmixViewModel.hpp"
#include "views/CliView.hpp"

int main(int argc, char* argv[]) {
    HatimDSP::UpmixViewModel viewModel;
    HatimDSP::CliView view(viewModel);

    if (!view.parse_args(argc, argv)) {
        return 1;
    }

    if (!view.run()) {
        return 1;
    }

    view.print_summary();
    return 0;
}
