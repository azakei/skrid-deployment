#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#--------------------------------
#
# Author            : Lasercata
# Last modification : 2024.07.25
# Version           : v1.0.0
#
#--------------------------------

'''File defining the user interface using argparse.'''

##-Imports
#---General
import argparse
import re
from pathlib import Path
from os.path import isfile, isdir, abspath

#---Project
from src.MeiToGraph import MeiToGraph
from src.utils import log, basename, write_file
from src.neo4j_connection import connect_to_neo4j, load_cypher_file
from neo4j.exceptions import Neo4jError


##-Init
version = '0.1.0'


##-Types
def folder_arg(f: str):
    '''
    Raises an argument parser error if `f` is not a folder.

    - f : the path to a folder, or not.
    '''

    if not isdir(f):
        raise argparse.ArgumentTypeError(f'"{f}" is not a folder')

    else:
        return f


##-Utils
def make_dump_fn(input_file: str, output_folder: str|None):
    '''
    Create the filename for the dump associated to the input file `input_file`.
    If `output_folder` is not None, it changes the path to this folder.

    - input_file    : the input mei filename ;
    - output_folder : the argparse `output_folder` option.
    '''

    b = basename(input_file) + '_dump.cypher'
    
    if output_folder == None:
        path = '/'.join(input_file.split('/')[:-1])
    else:
        if output_folder[-1] == '/':
            path = output_folder[:-1]
        else:
            path = output_folder

    return path + '/' + b


##-Ui parser
class ParserUi:
    '''Defines an argument parser'''

    def __init__(self):
        '''Initiate Parser'''

        #------Main parser
        #---Init
        examples = 'Examples :'
        examples += '\n\tconvert `file.mei`                       : ./main.py file.mei'
        examples += '\n\tconvert all mei files in the mei/ folder : ./main.py mei/*.mei'
        examples += '\n\tconvert all mei files in the sub path    : ./main.py **/*.mei'
        examples += '\n\tconvert all, overwrite, save in cypher/,'
        examples += '\n\t generate .cql, show progression         : ./main.py -nv -q load_all.cql -o cypher/ **/*.mei'
        examples += '\n\tload dumps from a manifest               : ./main.py --load load_all.cql'

        self.parser = argparse.ArgumentParser(
            prog='Musypher',
            description='Convert MEI files to Cypher dumps and optionally load them into Neo4j',
            epilog=examples,
            formatter_class=argparse.RawDescriptionHelpFormatter
        )

        #---Add arguments
        self.parser.add_argument(
            '-V', '--version',
            help='show version and exit',
            nargs=0,
            action=self.Version
        )
        self.parser.add_argument(
            '-v', '--verbose',
            action='store_true',
            help='print logs when a file is converted'
        )

        self.parser.add_argument(
            '-n', '--no-confirmation',
            action='store_true',
            help='Do not ask for confirmation before overwriting a file'
        )

        self.parser.add_argument(
            '-o', '--output-folder',
            type=folder_arg,
            help='save all dumps in the given folder'
        )

        self.parser.add_argument(
            '-q', '--cql',
            help='If enabled, create a manifest listing all generated dump files (one absolute path per line).'
        )
        self.parser.add_argument(
            '--load',
            type=str,
            help='load the given dump file or manifest into the Neo4j database using batched transactions'
        )
        self.parser.add_argument(
            '--uri',
            type=str,
            default='bolt://localhost:7687',
            help='the URI of the Neo4j database (default: bolt://localhost:7687)'
        )
        self.parser.add_argument(
            '--user',
            type=str,
            default='neo4j',
            help='Neo4j username (default: neo4j)'
        )
        self.parser.add_argument(
            '--password',
            type=str,
            default='12345678',
            help='Neo4j password (default: 12345678)'
        )

        self.parser.add_argument(
            'files',
            nargs='*',
            help='the MEI files to convert. For each file, it adds "_dump.cypher" to the basename of the file.'
        )

    def parse(self):
        '''Parse the args'''

        #---Get arguments
        args = self.parser.parse_args()

        if args.load:
            self._handle_load(args)
            return

        else:
            if len(args.files) == 0:
                log('error', 'No MEI files provided to convert.')
                return
            dump_files = []

            for k, f in enumerate(args.files):
                if not isfile(f):
                    log('warn', f'"{f}" is not a file !')

                else:
                    dump_fn = make_dump_fn(f, args.output_folder)

                    if args.verbose:
                        log('info', f'Converting file "{f}" to "{dump_fn}" ...')

                    converter = MeiToGraph(f, args.verbose)

                    res = None
                    try:
                        res = converter.to_file(dump_fn, args.no_confirmation)
                    except Exception as err:
                        print(f'Something went wrong for "{f}": {err}')

                    if res:
                        log('info', f'File "{f}" has been converted to cypher in file "{dump_fn}" ! {round((k + 1) / len(args.files) * 100)}% of files done !')
                        dump_files.append(dump_fn)

                    else:
                        log('info', f'Conversion for the file "{f}" has been canceled ! {round((k) / len(args.files) * 100)}% of files done !')
            
            if args.cql != None:
                if len(dump_files) == 0:
                    log('warn', f'Generation of {args.cql} canceled as no file was generated !')
                    return

                self._write_manifest_file(dump_files, args.cql, args.no_confirmation, args.verbose)

    def _handle_load(self, args):
        '''Load dumps into Neo4j according to CLI arguments.'''

        load_target = args.load

        if not isfile(load_target):
            log('error', f'Load file "{load_target}" not found.')
            return

        try:
            dump_files = self._extract_dump_targets(load_target)
        except ValueError as err:
            log('error', str(err))
            return

        if len(dump_files) == 0:
            log('warn', f'No dump files found in "{load_target}".')
            return

        try:
            driver = connect_to_neo4j(args.uri, args.user, args.password)
        except (Neo4jError, OSError) as err:
            log('error', f'Failed to connect to Neo4j: {err}')
            return

        try:
            success = self._load_dump_files(driver, dump_files, args.verbose)
        finally:
            driver.close()

        if success:
            log('info', f'Finished loading {len(dump_files)} dump file(s).')

    def _load_dump_files(self, driver, dump_files: list[str], verbose: bool) -> bool:
        '''Load the given dump files sequentially.'''

        total_statements = 0

        for index, dump_file in enumerate(dump_files, start=1):
            log('info', f'Loading dump {index}/{len(dump_files)}: {dump_file}')

            try:
                executed = load_cypher_file(driver, dump_file)
            except FileNotFoundError:
                log('error', f'Dump file "{dump_file}" not found. Aborting load.')
                return False
            except (Neo4jError, OSError) as err:
                log('error', f'Error while loading "{dump_file}": {err}')
                return False

            total_statements += executed

            if verbose:
                log('info', f'Executed {executed} statement(s) from "{dump_file}".')

        log('info', f'Executed {total_statements} statement(s) in total.')
        return True

    def _extract_dump_targets(self, manifest_path: str) -> list[str]:
        '''Extract dump file paths from a manifest or dump file.'''

        path = Path(manifest_path)

        if path.suffix.lower() == '.cypher':
            return [abspath(str(path))]

        apoc_pattern = re.compile(r"runFile\(['\"](?P<path>[^'\"]+)['\"]")

        dump_paths: list[str] = []

        with open(path, 'r', encoding='utf-8') as manifest:
            for raw_line in manifest:
                stripped = raw_line.strip()

                if stripped == '' or stripped.startswith('#') or stripped.startswith('//'):
                    continue

                match = apoc_pattern.search(stripped)

                if match:
                    candidate = match.group('path')
                else:
                    candidate = stripped

                candidate_path = Path(candidate)

                if not candidate_path.is_absolute():
                    candidate_path = (path.parent / candidate_path).resolve()
                else:
                    candidate_path = candidate_path.resolve()

                dump_paths.append(str(candidate_path))

        # Deduplicate while preserving order
        seen = set()
        unique_paths = []

        for dump in dump_paths:
            if dump not in seen:
                seen.add(dump)
                unique_paths.append(dump)

        return unique_paths

    def _write_manifest_file(self, dump_files: list[str], output_file: str, no_confirmation: bool = False, verbose: bool = False):
        '''
        Creates a manifest file with one absolute dump path per line.

        - dump_files      : the list of the .cypher filenames;
        - output_file     : the output manifest file;
        - no_confirmation : do not ask for confirmation before overwriting;
        - verbose         : log actions.
        '''

        content = ''.join(f"{abspath(dump_file)}\n" for dump_file in dump_files)

        if not write_file(output_file, content, no_confirmation, verbose):
            return

        log('info', f'File "{output_file}" written!')

    class Version(argparse.Action):
        '''Class used to show version.'''

        def __call__(self, parser, namespace, values, option_string):

            print(f'Musypher v{version}')
            parser.exit()

