# recolor.py
"""
ReColor core functions: simulate and correct color-vision deficiencies.

This file MUST NOT import itself. It exposes the `Core` class with two static methods:
 - simulate(...)
 - correct(...)

Expectations:
 - A `utils.py` must exist in the same package/folder and provide:
     - Transforms (with functions: lms_protanopia_sim, lms_deutranopia_sim, lms_tritanopia_sim,
       hybrid_protanomaly_deuteranomaly_sim, lms_to_rgb, correction_matrix)
     - Utils (with functions: load_lms, load_rgb)
 - This module does not import `recolor` anywhere (no self-import) to avoid circular imports.
"""

import argparse
import os
import numpy as np
from PIL import Image
import cv2

# import utilities (make sure utils.py is present and exports Transforms, Utils)
from utils import Transforms, Utils


class Core:
    @staticmethod
    def simulate(input_path: str,
                 simulate_type: str = 'protanopia',
                 simulate_degree_primary: float = 1.0,
                 simulate_degree_sec: float = 1.0,
                 return_type: str = 'save',
                 save_path: str = None):
        """
        Simulate color-vision deficiency on an input image.

        :param input_path: Path to input image file.
        :param simulate_type: 'protanopia' | 'deutranopia' | 'tritanopia' | 'hybrid'
        :param simulate_degree_primary: degree for primary simulation
        :param simulate_degree_sec: degree for hybrid secondary
        :param return_type: 'save' | 'np' | 'pil'
        :param save_path: required if return_type == 'save'
        :return: None (if save) or numpy array or PIL Image
        """
        assert simulate_type in ['protanopia', 'deutranopia', 'tritanopia', 'hybrid'], \
            'Invalid Simulate Type: {}'.format(simulate_type)

        # Load the image file in LMS colorspace (Utils.load_lms should return float in [0,1] range)
        img_lms = Utils.load_lms(input_path)

        if simulate_type == 'protanopia':
            transform = Transforms.lms_protanopia_sim(degree=simulate_degree_primary)
        elif simulate_type == 'deutranopia':
            transform = Transforms.lms_deutranopia_sim(degree=simulate_degree_primary)
        elif simulate_type == 'tritanopia':
            transform = Transforms.lms_tritanopia_sim(degree=simulate_degree_primary)
        else:
            transform = Transforms.hybrid_protanomaly_deuteranomaly_sim(degree_p=simulate_degree_primary,
                                                                        degree_d=simulate_degree_sec)

        # Transforming the LMS Image (matrix multiply)
        img_sim = np.dot(img_lms, transform)

        # Converting back to RGB colorspace (Transforms.lms_to_rgb should return proper matrix)
        img_sim_rgb = np.uint8(np.dot(img_sim, Transforms.lms_to_rgb()) * 255)

        if return_type == 'save':
            assert save_path is not None, 'No save path provided.'
            cv2.imwrite(save_path, img_sim_rgb)
            return

        if return_type == 'np':
            return img_sim_rgb

        if return_type == 'pil':
            return Image.fromarray(img_sim_rgb)

    @staticmethod
    def correct(input_path: str,
                protanopia_degree: float = 1.0,
                deutranopia_degree: float = 1.0,
                return_type: str = 'save',
                save_path: str = None):
        """
        Correct the image colors for color-vision deficiencies using correction matrix.

        :param input_path: path to input image
        :param protanopia_degree: degree of protanopia correction
        :param deutranopia_degree: degree of deuteranopia correction
        :param return_type: 'save' | 'np' | 'pil'
        :param save_path: required if return_type == 'save'
        :return: None or numpy array or PIL Image
        """
        # Load RGB image normalized to [0,1] float array via Utils.load_rgb
        img_rgb = Utils.load_rgb(input_path)

        # Get correction transform (3x3 matrix)
        transform = Transforms.correction_matrix(protanopia_degree=protanopia_degree,
                                                 deutranopia_degree=deutranopia_degree)

        # Apply correction matrix (assumes img_rgb values in [0,1], result in [0,1])
        img_corrected = np.uint8(np.dot(img_rgb, transform) * 255)

        if return_type == 'save':
            assert save_path is not None, 'No save path provided.'
            cv2.imwrite(save_path, img_corrected)
            return

        if return_type == 'np':
            return img_corrected

        if return_type == 'pil':
            return Image.fromarray(img_corrected)


# Optional: CLI wrapper if someone runs recolor.py directly
def parse_args():
    parser = argparse.ArgumentParser(
        description='Simulate and Correct Images for Color-Blindness')
    parser.add_argument('-input', type=str, help='Path to input image.')
    parser.add_argument('-output', type=str, help='Path to save the output image dir.')
    parser.add_argument('-sim_protanopia', action='store_true', default=False, help='Simulate Protanopia')
    parser.add_argument('-sim_deutranopia', action='store_true', default=False, help='Simulate Deutranopia')
    parser.add_argument('-sim_tritanopia', action='store_true', default=False, help='Simulate Tritanopia')
    parser.add_argument('-sim_hybrid', action='store_true', default=False, help='Simulate Hybrid')
    parser.add_argument('-correct_colors', action='store_true', default=False, help='Correct Image for Protanopia/Deutranopia')
    parser.add_argument('-run_all', action='store_true', default=False, help='Perform all simulations and corrections.')
    parser.add_argument('-protanopia_degree', type=float, default=1.0)
    parser.add_argument('-deutranopia_degree', type=float, default=1.0)
    parser.add_argument('-tritanopia_degree', type=float, default=1.0)
    args = parser.parse_args()
    return args


def main():
    args = parse_args()
    input_path = args.input
    image_name = os.path.basename(input_path)
    output_path = args.output
    assert os.path.isdir(output_path), 'Output path must be a Directory.'

    run_all = args.run_all

    if args.sim_protanopia or run_all:
        Core.simulate(input_path=input_path,
                      return_type='save',
                      save_path=os.path.join(output_path, f"sim_protanopia_{image_name}"),
                      simulate_type='protanopia',
                      simulate_degree_primary=args.protanopia_degree)

    if args.sim_deutranopia or run_all:
        Core.simulate(input_path=input_path,
                      return_type='save',
                      save_path=os.path.join(output_path, f"sim_deutranopia_{image_name}"),
                      simulate_type='deutranopia',
                      simulate_degree_primary=args.deutranopia_degree)

    if args.sim_tritanopia or run_all:
        Core.simulate(input_path=input_path,
                      return_type='save',
                      save_path=os.path.join(output_path, f"sim_tritanopia_{image_name}"),
                      simulate_type='tritanopia',
                      simulate_degree_primary=args.tritanopia_degree)

    if args.sim_hybrid or run_all:
        Core.simulate(input_path=input_path,
                      return_type='save',
                      save_path=os.path.join(output_path, f"sim_hybrid_{image_name}"),
                      simulate_type='hybrid',
                      simulate_degree_primary=args.protanopia_degree,
                      simulate_degree_sec=args.deutranopia_degree)

    if args.correct_colors or run_all:
        Core.correct(input_path=input_path,
                     return_type='save',
                     save_path=os.path.join(output_path, f"correct_colors_{image_name}"),
                     protanopia_degree=args.protanopia_degree,
                     deutranopia_degree=args.deutranopia_degree)

    print('ReColorLib completed running! Check output images in {}'.format(output_path))


if __name__ == '__main__':
    main()
