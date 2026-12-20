# lysimeter_analysis/load_cell_calibration.py

from math import isfinite

from colorama import Fore, Style, init

# Initialize colorama for colored output
init()

class LoadCellCalibration:
    def __init__(self):
        self.alpha = None
        self.beta = None
        self.calibration_factor = None
        self.lysimeter_type = None
        self.custom_values_provided = False  

    def set_alpha(self, alpha):
        self.alpha = alpha
        self.custom_values_provided = True
        self._update_calibration_factor()

    def set_beta(self, beta):
        self.beta = beta
        self.custom_values_provided = True
        self._update_calibration_factor()

    def _update_calibration_factor(self):
        if self.alpha is not None and self.beta is not None:
            if not all(isfinite(x) and x > 0 for x in (self.alpha, self.beta)):
                raise ValueError("Calibration slope and surface area must be finite and positive.")
            self.calibration_factor = (self.alpha * 1000) / (self.beta * 1000)
        else:
            self.calibration_factor = None

    def get_calibration_factor(self, lysimeter_type=None):
        if lysimeter_type == 'SL':
            self.alpha = 368.538
            self.beta = 2.341
            self.lysimeter_type = 'SL'
        elif lysimeter_type == 'LL' or not self.custom_values_provided:
            # AVRC November 2021 calibration, rounded as in Load Cell Calibration.pdf.
            self.alpha = 699.5922
            self.beta = 9.181
            self.lysimeter_type = 'LL'
            if lysimeter_type != 'LL':
                self._print_default_values_warning()
                self.lysimeter_type = 'LL (default)'
        else:
            self.lysimeter_type = 'Custom'

        self._update_calibration_factor()
        return self.calibration_factor

    def _print_default_values_warning(self):
        """
        Prints a warning message when neither a lysimeter type nor custom alpha and beta
        values are provided.
        """
        print(
            Fore.YELLOW + 
            "Warning: No lysimeter type or custom alpha/beta values provided. "
            "Default LL values are being used. Please see the report for details." + 
            Style.RESET_ALL
        )

    def calculate_calibration_factor(self):
        self._update_calibration_factor()
        return self.calibration_factor
